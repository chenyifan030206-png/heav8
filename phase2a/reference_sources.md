# 原始来源与置信等级

只读检查 HEA_v7 的工作区、当地历史审计和 origin/master Git 对象。远端 master 对账为 `4d605e858e0e81e57bc406e8afdda0ec5ca72744`。本地工作树 HEAD 为 `76187f2445cdab12f8a02c477a6f158b9fdf335f`，另有未提交内容。区分作者确认的共同标称工艺、原始仪器证据、准备文档和未取得的真实执行记录。

| ID | 来源与定位 |
|---|---|
| U01 | HEA_v8 当前作者指定成分及冻结总纲 `agent.md §1`。它固定研究目标，历史身份需与原始记录交叉核验 |
| V01 | HEA_v7 origin/master 的 `manuscript/latex/sections/04_results_discussion.tex` 候选配方表；本机 `manuscript/workflow_audits/s45_d_formal_integration_20261124/SOURCE_TRACE_MAP.csv` 第 2–5 行及 `s43_s45_unified_mechanism_codex_20261103/FIG7_GLOBAL_LOCAL_SHAP_LINKS.csv` A、D 两行 |
| V02 | 远端 Git Blob `manuscript/latex/exp/tensile_authoritative_20261124/raw/A.is_metal.pdf` 页 1，SHA-256 `fb324ac0d446b971706125458a830dcfaf6eba1290da710f309148f488c4072e`，本机江西报告同样核对 |
| V03 | 同目录 `D.is_metal.pdf` 页 1，SHA-256 `375feac8779108dd35cfbf66262bfa22e0c022e3e7f9bac96371ecd1e1eaf527` |
| V04 | 本机 `manuscript/workflow_audits/s35_final_sync_20261028/SOURCE_TRACE_MAP.csv` 与 `SOURCE_AND_OPEN_ISSUES.md`；作者确认的工艺和方法值，历史执行日志未见 |
| V05 | 本机 `manuscript/latex/exp/试验方案.doc` 的“流程”段，SHA-256 `8a8a6e12fcf1777257e66e6125575c65f9b97dc5823bc115ebd68483bf4576f6`；工艺试验准备文字，VC-1 单道和后续多层意向不足以确证 A 或 D 的实际制造设置 |
| V06 | 本机 `manuscript/workflow_audits/experimental_feedback_candidate_route_v1_20260720/POWDER_ASSUMPTION_AND_COA_STATUS.md`；既有称量为暂定配方，原料 COA/批号未闭合 |
| V07 | 同 V04 审计包 `TENSILE_NATIVE_METADATA.csv` 的 A、D 2 个槽位记录；每种材料只有一个带完成时间的拉伸试样 |
| V08 | 本机 `manuscript/workflow_audits/ad_experimental_provenance_reconciliation_20261103/PR31_*` 相关审计、`AUTHOR_REVIEW_SUMMARY_ZH.md` 和 `pr31_intake/HARDNESS_TENSILE_VERSION_CROSSWALK.csv`。A 有 20 个已登记压痕，历史固定 10 点的位置同一性未闭合 |

INSTRUMENT_PRIMARY 为实际测试报告，不代表已认证整条制造谱系。AUTHOR_REPORTED_COMMON 为共同历史报告值，没有逐构件实测日志。CORROBORATED 是作者口径得到仪器元数据的部分支持。TRACEABLE_IDENTITY 是文档候选、试样与化学的原有可追溯关联。UNKNOWN 表示本轮未获证据。所有历史数值保留，原实验文件仍在 v7。
