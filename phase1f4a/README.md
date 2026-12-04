# Phase I-F4a 复现

从新分支仓库根目录运行。复用 F4 的 Python 3.12、NumPy 2.5.5、SciPy 1.18.1、pandas 2.2.3、scikit-learn 1.9.1。TabPFN 复用官方 3.5 Fast 的本地权重与哈希验证。所有模拟选择和评价在固定配置或源代码中显式登记。

```text
python -m unittest phase1f4a.test_f4a -v
python -m phase1f4a.audit
python -m phase1f4a.oracle
python -m phase1f4a.non_gaussian
python -m phase1f4a.attribution
python -m phase1f4a.mixtures
python -m phase1f4a.tensile --parent "<HEA_v8 主目录>"
python -m phase1f4a.design
python -m phase1f4a.summary
```

`--no-tabpfn` 允许独立复现其余真实比较。原任务协方差及生成参数落在 `local/oracle_metadata.jsonl.gz`。其记录仅供评价，预测器接收历史 Context、无标签 Query 及按阶段开放的辅助观测。已有 Agent 文件和历史工作树均只读。
