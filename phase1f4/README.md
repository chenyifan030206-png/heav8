# Phase I-F4 CIL

`contracts.py` 隔离 Context、Query 和 QueryEvidence。`models.py` 集中实现独立 Matérn、固定 T 内部先验、精确边缘对照共享、概率后验和条件证据。`metrics.py` 组合完整混合。`data_audit.py` 审计字段、配对、E/M/S 方向和秩。`numerics.py` 对账已有 QR/SVD 与 Cholesky。`synthetic.py` 运行注册 smoke、DEV/压力和风险曲线。`f3_replay.py` 复用冻结合成任务回放匹配 W0/W2。`real.py` 运行联合接口、基准、真实分组及联合拉伸。`contrast_run.py` 运行有限方向和匹配端点诊断。分阶段通过 `run.py` 执行，旧阶段目录只读。

环境为 Python 3.12、NumPy 2.5.5、SciPy 1.18.1、scikit-learn 1.9.1、pandas 2.2.3。复用 F3 的合法 DEV 文件及官方 TabPFN-3.5 Fast 权重。CI 验证数学、隔离与数值，无专有权重需求。

```text
python -m unittest phase1f4.test_cil -v
python -m phase1f4.run --stage all --parent "<HEA_v8 原始本地根目录>"
python -m phase1f4.f3_replay
python -m phase1f4.summary
```

可用 `--stage` 单独运行；`--resume` 仅按报告文件存在跳过阶段，修改配置前先在独立环境运行。若缺官方权重，可运行 `python -m phase1f4.real "<同一根目录>" --no-tabpfn` 执行其余对照。逐条真实预测保存在 `local/`。配方级重复评分并不确定构件独立性。试验脚本的种子和预算须与冻结配置同时审计。
