"""Export aggregate, redistributable evidence while retaining all row-level files locally."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import pandas as pd

from .data import DEV, PROTOCOL_SHA, digest, write_json


def publish(local, out):
    deliverables=local/"deliverables"
    ledger=pd.read_csv(deliverables/"run_ledger.csv")
    canonical={"benchmark":100,"confirm":50,"learning":870,"calibrate":20,
               "reproduce":20,"sensitivity":40,"pressure":34,"aux-permute":400,"target-permute":400,"stress":10}
    for stage,n in canonical.items():
        stage_info=ledger[ledger.stage==stage]
        if len(stage_info)!=1 or int(stage_info.finished.iloc[0])!=n:
            raise ValueError(f"Cannot prepare final aggregate; run {stage} is incomplete")
    g=pd.read_csv(deliverables/"gates.csv")
    c=pd.read_csv(deliverables/"metrics.csv")
    effect=pd.read_csv(deliverables/"negative_transfer.csv")
    learning=pd.read_csv(deliverables/"learning_curves.csv")
    cover=pd.read_csv(deliverables/"uncertainty.csv")
    decisions=pd.read_csv(deliverables/"fold_decisions.csv")
    validation=json.loads((local/"validation.json").read_text(encoding="utf-8"))
    opening=json.loads((local/"confirm_open_log.json").read_text(encoding="utf-8"))
    freeze=json.loads((local/"dev_freeze.json").read_text(encoding="utf-8"))
    with (deliverables/"inner_trials.jsonl").open(encoding="utf-8") as f:
        inner_count=sum(1 for _ in f)
    with (deliverables/"fit_provenance.jsonl").open(encoding="utf-8") as f:
        fit_count=sum(1 for _ in f)
    outputs={
        "metrics":c[c.stage.isin(["benchmark","confirm","stress","sensitivity","pressure"])],
        "negative_transfer":effect[effect.stage.isin(["benchmark","confirm","sensitivity"])],
        "learning_curves":learning,
        "uncertainty":cover,
        "gates":g,
        "run_ledger":ledger,
    }
    for key,table in outputs.items():
        table.to_csv(out/(key+".csv"),index=False)
    confirm_summary=dict(opening,DEV_commit=freeze["commit"],protocol_sha256=PROTOCOL_SHA)
    write_json(out/"confirm_open_log.json",confirm_summary)
    write_json(out/"validation.json",validation)

    e=effect.query("stage=='benchmark' and model=='SELECT' and reference=='BASE'")
    l=learning.query("model=='SELECT' and folds>=4")
    conf=effect.query("stage=='confirm' and model=='SELECT' and reference=='BASE'")
    cc=c.query("stage=='benchmark' and seed==42 and model in ['BASE','C0','SELECT']")
    rubric=g.set_index("gate").status
    mean_effect=e.groupby("study").improvement.median().mean()
    t=[
        "# HEA_v8 Phase I-B v1.1 研究报告", "",
        "## 结论", "",
        f"**EXPLORATORY_NUMERIC_FAIL。** 四域五次 CV 的等域平均改善为 {mean_effect:.2f}%，门槛为 5%。"
        "当前数据只支持部分域得到收益，是否进入离线工艺窗口由锁定门槛判定。",
        "",
        "| DEV域 | 拟合分组 | 五次CV中位改善 (%) | 主种子改善 (%) | 8组改善 (%) | 10组改善 (%) |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for source,n in zip(DEV,[25,16,15,13]):
        k=e[e.study==source]
        s=[l[(l.study==source)&(l.budget==budget)].gain.median() for budget in ("8","10")]
        t.append(f"| {source} | {n} | {k.improvement.median():+.2f} | {k[k.seed==42].improvement.iloc[0]:+.2f} | {s[0]:+.2f} | {s[1]:+.2f} |")
    by_gate=g.set_index("gate")
    lines=[f"- **{k} {v}**。{by_gate.loc[k,'evidence']}" for k,v in rubric.items()]
    t += ["", "## 锁定门槛", "", *lines, "",
          "## 主种子配方级 OOF", "",
          "| 来源 | 模型 | MAE (HV) | RMSE (HV) | pooled R² |",
          "|---|---|---:|---:|---:|"]
    for source in DEV:
        for row in cc[cc.study==source].itertuples():
            t.append(f"| {row.study} | {row.model} | {row.MAE:.3f} | {row.RMSE:.3f} | {row.R2:.4f} |")
    t += ["", "全部模型和 5 套种子的实际数值见 [性能汇总](metrics.csv)。按分组报告误差，各域硬度载荷保持原始定义。主种子域内的相对效果、2,000 次配对 bootstrap 和 Fraw/F2 均可追溯。[配对效应](negative_transfer.csv) · [预算与覆盖](learning_curves.csv)",
          "", "## 负迁移、辅助信息价值与不确定性", "",
          "| DEV域 | ungated C1 vs C0 中位 (%) | C2 vs C0 中位 (%) | C2零权重 | SELECT回退BASE | C3相对无保护中位 (%) |",
          "|---|---:|---:|---:|---:|---:|"]
    d=decisions.query("run=='benchmark' and stage=='benchmark'")
    for source in DEV:
        w=d.loc[(d.study==source)&(d.model=="C2"),"weight"]
        b=d.loc[(d.study==source)&(d.model=="SELECT"),"selected"]
        sr=effect.query("stage=='benchmark' and study==@source")
        def ratio(name, ref):
            return sr.query("model==@name and reference==@ref").improvement.median()
        t.append(f"| {source} | {ratio('C1','C0'):+.2f} | {ratio('C2','C0'):+.2f} | {(w==0).sum()}/{len(w)} | {(b=='BASE').sum()}/{len(b)} | {ratio('C3','C3_nogate'):+.2f} |")
    selection_counts=d[d.model=="SELECT"].selected.value_counts().to_dict()
    oracle=effect.query("stage=='benchmark' and study=='HEA25' and reference=='F1_gp_matched'")
    o1=oracle[oracle.model=="O1_gp"].improvement.median()
    o2=oracle[oracle.model=="O2_gp"].improvement.median()
    t += [
        "",
        f"C2 相较无保护级联在四域都缓解了退化，但相对 C0 的中位改善四域均为负。C3 与其无保护变体相比也存在域间差异。SELECT 在外折的选择次数为 {selection_counts}。回退比例与预测效益分别报告。",
        "",
        f"实测中间量的 O1/O2 分析用于沉积后条件预测。HEA25 的 O1 GP 和 O2 GP 中位改善分别为 {o1:+.2f}% 和 {o2:+.2f}%，参照固定直接 GP。其余三域的相同 GP 对照没有给出一致改善。D04 加入实测孔隙条件的结果列在配对表。这里只估计条件预测性能。",
        "",
        "原始观测 GP 区间、上游独立任务抽样的条件级联 Monte Carlo 及全流程交叉拟合残差区间分别登记。残差区间的覆盖只是回顾性估计，尤其要同时检查区间宽度。[覆盖率、区间宽度与 Winkler 分数](uncertainty.csv)",
        "",
        "| DEV域 | SELECT 90%残差区间覆盖 | 平均宽度 (HV) |",
        "|---|---:|---:|",
    ]
    for row in cover.query("stage=='calibrate' and model=='SELECT' and interval=='CV-residual' and nominal==90").itertuples():
        t.append(f"| {row.study} | {row.covered}/{row.n} | {row.width:.2f} |")
    t += ["", "## 独立来源复核", "",
          "两个复核域均在 DEV 哈希冻结后按照固定算法运行各 25 个外折。D03 仍缺单道归属证据，D05 是内壁旋转域。D06、D08 的订阅原件未能核验，所以 G3 无合格新单道来源。该复核估计的是各来源内的泛化表现。",
          "", "| 来源 | 配方组 | 五次CV中位 SELECT 改善 (%) |", "|---|---:|---:|"]
    for source in ("D03","D05"):
        n=opening["sources"][source].get("recipe_count",0)
        t.append(f"| {source} | {n} | {conf[conf.study==source].improvement.median():+.2f} |")
    t += ["", "D09 的五输入混合成分压力域和 D10 的 36 行实测直接硬度压力域完成主种子复核。D10 未使用 164 条合成记录，也未将腐蚀电流作为几何辅助量。",
          "", "## 完整性、复现与附件", "",
          f"- 原始锁定协议哈希为 `{PROTOCOL_SHA}`。DEV 冻结提交为 `{freeze['commit']}`。",
          f"- 清洁环境复现与组来源检查见 [validation.json](validation.json)。核对了主种子 C0、SELECT 各 69 条预测。",
          f"- {int(ledger.finished.sum()):,} 个作业记录落盘，包含诊断性烟雾测试、精确子集重用和清洁复现。原始调参 {inner_count:,} 条、拟合审计 {fit_count:,} 条。完整 OOF、成功及失败候选、哈希、源 CSV 与 8 幅图保存在本机交付目录。",
          "- 20 次硬度置乱和 20 次辅助标签置乱的全部复核运行保存在本机，置乱结果不作为 G1–G4 的筛选输入。",
          "- 主动学习回放按 G1/G2 失败标为 NOT_RUN_BY_PROTOCOL。M03 因坐标语义未核实标为 SPATIAL_BLOCKED。D07 缺逐工况可追溯测量表，没有以回归或图面推测数值。",
          "", "[来源和语义](source_semantics.csv) · [工程与阻塞](limitations.md) · [执行账本](run_ledger.csv) · [确认开放日志](confirm_open_log.json)"]
    t += ["", "## 负迁移次数与置乱对照", "",
          "| DEV域 | C1负迁移 | C2负迁移 | C3无保护负迁移 | C3带回退负迁移 | HV置乱的SELECT改善 (%) | 辅助置乱的C2改善 (%) |",
          "|---|---:|---:|---:|---:|---:|---:|"]
    for source in DEV:
        p=effect.query("stage=='benchmark' and study==@source and reference=='C0'")
        values=[f"{int(p[p.model==name].negative.sum())}/{len(p[p.model==name])}"
                for name in ("C1","C2","C3_nogate","C3")]
        tnull=effect.query("stage=='target-permute' and study==@source and model=='SELECT' and reference=='BASE'")
        anull=effect.query("stage=='aux-permute' and study==@source and model=='C2' and reference=='C0'")
        t.append("| " + " | ".join([source,*values,f"{tnull.improvement.median():+.2f}",
                                          f"{anull.improvement.median():+.2f}"]) + " |")
    t += ["", "负迁移以相对 C0 的改善低于 −5% 计。置乱结果是每域各 20 次的中位数，完整分布保存在本机。"]
    (out/"research_report_zh.md").write_text("\n".join(t)+"\n",encoding="utf-8")
    write_json(out/"manifest.json",{"protocol":PROTOCOL_SHA,
                                   "local_delivery_sha256":digest(deliverables/"manifest.json"),
                                   "public_artifacts":{p.name:sha256(p.read_bytes().replace(b"\r\n",b"\n")).hexdigest()
                                                       for p in sorted(out.glob("*"))
                                                       if p.is_file() and p.name!="manifest.json"}})


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("local",type=Path)
    parser.add_argument("out",type=Path)
    args=parser.parse_args()
    publish(args.local,args.out)
