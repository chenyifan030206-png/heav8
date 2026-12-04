# Phase I 至 I-H 收尾档案

冻结基准为 I-H `1575e86e53864b95772b1594d6efffac16b1f6e0`。此前开发数据沿用原角色，未生成或重新解释任何 Phase I 指标。本分支没有登记单独的 Phase I-D 冻结报告。以下含 I-B 的文献 V3 与正式模型两条记录。

| 阶段 | 冻结证据 | 主要结论 |
|---|---|---|
| I | [G0–G3](../reports/phase1/results/gate_report.md)，382e94c | 工程可复现；特殊物理 GP G1 失败，几何函数最好改善 0.86%，主动回放 G3 失败。EXPLORATORY_NUMERIC_FAIL |
| I-B 文献 | [V3 审计](../phase1b_literature/reports/v3_download_report.md)，73e6ec7 | 保存取得的全文与失败登记；文献资格与独立实验资格分开 |
| I-B 模型 | [锁定分析](../phase1b/reports/research_report_zh.md)，21d2367 | G1 1.82% 未达 5%，G2 失败，G3 不确定。EXPLORATORY_NUMERIC_FAIL |
| I-C | [可学习性](../phase1c/reports/phase1c_research_report_zh.md)，c8b3044 | DIAGNOSTIC_COMPLETE_FOR_REVIEW；响应和中心离散性不等同可推广噪声，历史 G1–G3 判定保留 |
| I-E | [锚点迁移](../phase1e/phase1e_pilot_report_zh.md)，2c91ab9 | DATA_INSUFFICIENT；合成可验证相对偏移代数，缺可比的跨来源迁移数据 |
| I-F | [HP-PFN](../phase1f/phase1f_research_report_zh.md)，ec92669 | 解析标准化 RMSE 0.2313、方差误差 37.78%，原门槛失败；DATA_LIMITED |
| I-F2 | [显式推断](../phase1f2/phase1f2_research_report_zh.md)，92851ae | 两条正态数值路径正常条件通过；专用先验和共享未显示相对独立模型稳定优势 |
| I-F3 | [不确定先验](../phase1f3/reports/phase1f3_research_report_zh.md)，7146877 | 通用积分有对照价值；响应级回退降低严重负迁移但覆盖低。DATA_LIMITED |
| I-F4 | [方向框架](../phase1f4/reports/phase1f4_research_report_zh.md)，9feb756 | FRAMEWORK_READY；共享增量失败，真实跨尺度 DATA_LIMITED |
| I-F4a | [信息上界](../phase1f4a/reports/phase1f4a_research_report_zh.md)，5a446a3 | 原合成设定理论 CRPS 平均改善 0.0221%，共享暂停 |
| I-G | [真实配对](../phase1g/reports/phase1g_research_report_zh.md)，230bb06 | Luo Ti64 有加工后孔隙率信号；预测辅助量无稳定增量，AIMEN 结果表明均值构造重要。DATA_LIMITED |
| I-H | [趋势、差值和回放](../phase1h/reports/phase1h_research_report_zh.md)，1575e86 | 方向收缩中位 CRPS 恶化 1.99%，严格差值 MAE 恶化 5.40%；目标对照选点不及 maximin。没有 A 合金独立验证 |

Phase II-A 保留显示可运行的数学和基线。特殊锚定、方向共享、方向收缩、目标对照选点及摊销 PFN 保留代码和历史证据，暂停作为主线。各模块恢复研发所需的真实证据列在 [模块登记](algorithm_module_registry.csv)。
