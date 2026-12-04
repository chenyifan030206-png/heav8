# 研发状态

| 模块 | 本阶段判断 | 证据 |
|---|---|---|
| M0 配方分组、观测契约 | FRAMEWORK_READY；A 尚缺可比多层组 | 原 Phase I-G 来源清单及本轮预测分组 |
| M1 E/M/S 对照 | DATA_LIMITED；AIMEN 无严格单方向配对 | contrast_identifiability.csv |
| M2 联合概率与有限积分 | FRAMEWORK_READY；保留普通趋势 GP、通用积分和岭，共同比较 | matched_predictor_metrics.csv；自动测试 |
| M2 方向收缩与锚定增量 | EXPLORATORY_NUMERIC_FAIL；保留诊断代码与负结果，暂停作为主模型 | development_screen.csv |
| M3 方向共享 | 暂停 | I-G 冻结证据 |
| M4 力学参数化 | FRAMEWORK_READY；真实差值与构件级校准 DATA_LIMITED | mechanical_transform_ablation.csv |
| M5 真实质量与 Pareto | DATA_LIMITED | 无 A 前瞻质量与拉伸 |
| M6 对照信息选点 | EXPLORATORY_NUMERIC_FAIL；仅保留软件回放和预算方法 | offline_replay_metrics.csv；design_budget_comparison.csv |
