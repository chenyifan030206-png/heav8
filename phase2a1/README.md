# Phase II-A1 作者审核包

材料身份已按原始候选表和拉伸报告勘误。未来目标 A 或 D、可比参考和制造预算均待作者审批。本目录基于 PR #13 的冻结提交 `411dafd00123464fc54a17df4ed9603cadf5e0a6`。

- [材料身份勘误](material_identity_erratum.md) · [受影响文件和研究解释](affected_files.csv) · [agent.md v1.1 草案](agent_v1.1_draft.md)
- [历史谱系及新参考准备](traceability.md) · [实验室确认表](lab_confirmation.md)
- [三种多层预算](budget_supplement.md) · [方差、秩与自由度明细](multilayer_budget_sensitivity.csv)

单道保留 12 种不同配方、4 道独立重复、4 道前瞻验证。沿用 PR #13 的共同 Maximin／D-optimal 抽象点集作为优先审核底稿，保留中心及正负 E/M/S 匹配方向。两方法最终点集相同，二阶秩 10，条件数 12.36。实际联合可制造域、控制分辨率、送粉标定和光斑确认后，才具备审核由归一化坐标到实机的映射条件。[冻结点表](../phase2a/budget/single_track_abstract_points.csv)

复算仅需仓库根目录运行 `python -m phase2a1.budget`（NumPy 2.3.5）。本轮无模型训练和实机实验。
