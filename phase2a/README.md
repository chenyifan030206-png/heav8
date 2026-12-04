# Phase II-A 工作区

从仓库根目录运行。只生成抽象预算和检查数据契约。Python 3.12，预算所用 NumPy 2.3.5。

```text
python -m phase2a.budget
python -m phase2a.intake validate phase2a/templates
python -m unittest discover -s phase2a/tests -v
```

用 `python -m phase2a.intake generate <新的录入目录>` 为受控数据区创建模板。命令对已有模板拒绝覆盖。填入后运行 `validate` 检查列、实体关系、部分单位和角色冲突。数据签收同时人工核对同名配方的实际容差、切割链、曲线 SHA-256 文件和保持封存的访问权。引入同期区组参考时可复用参考 recipe_id，构件 use_role 必须登记为 PROSPECTIVE_BLOCK_REFERENCE，其 independence_group 只属于封存组。

预算 CSV 中的 E/M/S 仅使用抽象无量纲坐标。实际设备参数之来源和缺项只在历史审核与机器清单登记。 [中文实验准备报告](experimental_readiness_report_zh.md)
