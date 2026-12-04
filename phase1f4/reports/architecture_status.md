# 研发架构状态

| 模块 | 输入与假设 | 证据 | 判定与后续 |
|---|---|---|---|
| M0 | 既有来源、独立配方和合法观测 | data_pairing_registry.csv、leakage_test_report.md | FRAMEWORK_READY。真实跨尺度 DATA_LIMITED |
| M1 | 经核验的命名工艺量，E/M/S 可控方向 | contrast_coverage.csv、identifiability_diagnostics.csv、contrast_functional_real.csv | EXPERIMENTAL_SIGNAL 限少数域的 E/M 覆盖；尚无严格 S 配对 |
| M2 | 历史拟合冻结，通用 Matérn 节点 | solver_and_marginal_tests.csv、real_dev_metrics.csv | FRAMEWORK_READY。病态组单列 |
| M3 | 完整块边缘固定，rank 1 对照共享 | matched_baselines.csv、risk_benefit_summary.csv、f3_matched_replay.csv | 仅 DEV/合成。保留可复用数学实现，不提升为主算法 |
| M4 | 宏观定义可用的域内共同测试集合 | joint_tensile_metrics.csv | EXPERIMENTAL_SIGNAL 限所列域。未知定义持保守解释 |
| M5 | 真实联合验证和作者批准 | 未满足 R6 依赖 | DATA_LIMITED，未运行 |
| M6 | 真实证据及新增独立来源 | data_pairing_registry.csv | DATA_LIMITED，未运行采集比较或设备建议 |

M1 与 M3 使用同一相对工艺方向的数学解释。模拟中的对照向量以训练尺度白化，并对固定锚点差分归一化。缺真实跨尺度验证时无需增加 rank 或修改物理目标。
