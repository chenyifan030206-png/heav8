# F4a 架构状态

| 模块 | 状态 | 证据及后续 |
|---|---|---|
| M0 配对及可见性 | FRAMEWORK_READY / DATA_LIMITED | F4 的观测契约保留。真实配对不足，无法评价跨尺度共享 |
| M1 方向与泛函 | FRAMEWORK_READY | effective_direction_projection.csv、direction_counterfactuals.csv、virtual_information_design.csv。信息价值是模型内理论量 |
| M2 显式概率 | FRAMEWORK_READY | oracle_information_ceiling.csv、mixture_variance_verification.csv 和自动测试。保留历史病态矩阵边界 |
| M3 跨尺度方向共享 | EXPLORATORY_NUMERIC_FAIL / 暂停 | 原任务平均理论信息很小，高信息控制下完整 oracle 可受益，未知模型未保持该收益。本轮不再调门控 |
| M4 域内联合拉伸 | DATA_LIMITED | joint_tensile_comparison.csv、joint_probability_calibration.csv。没有跨域一致优势，保留 T0–T3 诊断代码 |
| M5 真实决策 | DATA_LIMITED | 缺真实跨尺度与独立验证条件，未启动 |
| M6 信息设计 | FRAMEWORK_READY（纯数学） / DATA_LIMITED（真实） | 固定虚拟测量池通过零信息和正向检查，未运行主动学习或设备设计 |
