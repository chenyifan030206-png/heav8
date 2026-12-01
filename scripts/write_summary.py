"""Build the reviewer-facing report from released numeric artifacts."""
from pathlib import Path
import json
import xml.etree.ElementTree as etree

import pandas as pd

from heav8.gates import evaluate

ROOT=Path("reports/phase1")
LOCKED="395cc5b2f861285545821217fde146f5576360a1"
TARGETS=("W_mm","H_mm","dilution_fraction","HV")

def main():
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("results",type=Path)
    args=parser.parse_args()
    out=args.results
    reproduction=json.loads((ROOT/"clean_reproduction.json").read_text())
    fit_audit=json.loads((ROOT/"fit_audit.json").read_text())
    completed=json.loads((ROOT/"execution_coverage.json").read_text())
    suite=etree.parse(ROOT/"pytest.xml").find("testsuite")
    passed=int(suite.get("tests"))-sum(int(suite.get(k,0)) for k in ["errors","failures","skipped"])
    state=evaluate(out,reproduction,passed if fit_audit["status"]=="PASS" else 0)
    lines=["# HEA_v8 Phase I 算法预研究报告","",
          f"**研究状态 {state['status']}**","",
          f"锁定协议 {LOCKED}。结果来自公开文献中的实际历史工艺组。",
          f"离线测试 {passed} 项通过。拟合及回放日志审计 {fit_audit['status']}，覆盖 {sum(fit_audit['checks'].values()):,} 项记录检查。",
          f"干净环境复现覆盖 {reproduction['paired_predictions']} 条核心预测。最大绝对预测差 {reproduction['maximum_absolute_deltas']['yhat']:.3g}。",
          "", "## 数据范围","",
          "| 数据集 | 已审计记录 | 工艺条件分组 | 原始来源 |",
          "|---|---:|---:|---|",
          "| HEA25 | 25 道 | 25 | 10.3390/ma18194463 表 4–5 |",
          "| HEA16 | 16 道 | 16 | 10.3390/ma17174243 表 4 |",
          "| IN71820 | 20 道 | 20 | 10.1007/s40194-026-02629-2 附录表 4–5 |",
          "| SS316L45 | 45 道 | 45 | PMC12351335 表 2–3及 DataCite 10.1184/R1/26065804 |",
          "| Ti64 | 125 条工艺参数，50 个编号截面图 | 125 个配方，试片分组未知 | 10.5281/zenodo.19727700 |",
          "| HEA8_LOCAL | 0 | 0 | 空数据架构 |",
          "",
          "已出版的核心表未提供轨道到试片或批次的映射。分组数以唯一工艺条件为独立性假设。HEA16 硬度标注与方法存在冲突，按原表保留，域间独立建模。",
          "", "## 主要比较","",
          "HEA25 主种子 42。每格为 MAE / RMSE / pooled OOF R²。宽度和高度单位 mm，稀释率单位为百分点，硬度为原文 HV0.2。",
          "", "| 模型 / 特征 | 宽度 | 高度 | 稀释率 | 硬度 |","|---|---:|---:|---:|---:|"]
    data=pd.read_csv(out/"metrics.csv")
    case=data.query("dataset=='HEA25' and repeat==42 and status=='OK'")
    for (model,feature),g in case.groupby(["model","feature"]):
        metrics=g.set_index("target")
        fields=[(" / ".join(f"{metrics.loc[t,c]:.4g}" for c in ["mae","rmse","r2"])
                 if t in metrics.index else "NA") for t in TARGETS]
        lines.append("| "+f"{model} / {feature}"+" | "+" | ".join(fields)+" |")
    lines.extend(["","## 物理坐标、结构核和外部复制","",
                  "| 对照 | 主种子平均相对改善 | 五次划分中位数 |",
                  "|---|---:|---:|"])
    def percent(x):
        return f"{x:.2%}" if x is not None else "NA"
    for label,row in state["G1_comparisons"].items():
        lines.append(f"| {label} | {percent(row['primary'])} | {percent(row['repeat_median'])} |")
    base=pd.read_csv(out/"paired.csv")
    m6=base.query("dataset=='HEA25' and repeat==42 and model=='M6' and feature=='F2' and baseline=='M6/F1'")
    if len(m6)==4:
        lines.extend(["",f"同型号 GP 仅改变坐标时，四目标平均相对改善 {m6.improvement.mean():.2%}。物理坐标为可逆重参数化。"])
    lines.extend(["","## 不确定性","",
                  "HEA25 PROXY-GP 主种子 90% 观测预测区间。覆盖分数基于每条留出道。区间宽度使用对应响应单位。",
                  "","| 指标 | 覆盖 | 平均宽度 | 二项 95% 区间 |","|---|---:|---:|---:|"])
    intervals=pd.read_csv(out/"intervals.csv")
    chosen=intervals.query("dataset=='HEA25' and repeat==42 and model=='M9' and nominal==0.9")
    for x in chosen.itertuples():
        lines.append(f"| {x.target} | {x.covered}/{x.n} | {x.mean_width:.4g} | [{x.cp95_lo:.1%}, {x.cp95_hi:.1%}] |")
    functional=pd.read_csv(out/"functional_summary.csv")
    lines.extend(["","## 空间函数与主动学习","",
                  "| IN718 整道留出方法 | 平均轨道积分 MAE (mm) |","|---|---:|"])
    for x in functional.itertuples():
        lines.append(f"| {x.method} | {x.mae:.6f} |")
    lines.extend(["",f"最佳函数模型相对独立位置 GP 改善 {state['G2_gain']:.2%}。该任务评价的是几何轮廓。",
                  "", "HEA25 主动学习以固定有限池回放，四策略共享初始六组。",""])
    for k,v in state["G3_active"].items():
        lines.append(f"- {k.replace('_',' ')} = {v}")
    lines.extend(["","## 执行覆盖及文件","",
                  f"- 预定模型—目标—特征—重复比较共 {completed['benchmark']['expected_cases']} 项，"
                  f"完整 OOF 记录 {completed['benchmark']['complete_cases']} 项。",
                  "- [完整性能](metrics.csv)、[OOF 逐道记录](oof_predictions.csv)、[配对消融](paired.csv)和[区间统计](intervals.csv)。",
                  "- [学习曲线](learning_curves.csv)、[函数预测](profile_predictions.csv)、[主动学习查询](active_trace.csv)和[预算 AUC](active_auc.csv)。",
                  "- [门槛判定](gate_report.md)、[数据审计](../data_audit.md)、[日志清单](../artifacts/manifest.json)和[执行覆盖](../execution_coverage.json)。",
                  "- [代码复现](../reproduce.md)、[运行修正](../run_corrections.md)和[局限](../limitations.md)。",
                  "",
                  "Phase I 在审核节点停止。未开展本地熔覆和虚拟实验。"])
    (out/"research_report_zh.md").write_text("\n".join(lines)+"\n",encoding="utf-8")

if __name__=="__main__":
    main()
