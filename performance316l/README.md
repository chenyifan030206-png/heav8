# 316L 第三轮复现

本轮基于 PR #16 `0aabebcc30eb54df8132ca86fc7f922f361f7c16`。项目根目录运行，Python 3.12，NumPy 2.5.5、pandas 2.2.3、SciPy 1.18.1、scikit-learn 1.9.1。使用 PR15 校验过的 S02 数表。TabPFN 需要同一主工作树的官方 Fast 权重及已安装运行时，先核验 SHA。公开数值来源见 [登记表](source_registry.csv)。

```text
python -m performance316l.pilagatti
python -m performance316l.ni60
python -m performance316l.run replay
python -m performance316l.run validation
python -m performance316l.run tab
python -m performance316l.run tab_replay
python -m unittest performance316l.test_replay structured316l.test_model specific316l.test_specific -v
```

抽取入口为 `python -m performance316l.pilagatti --extract`（官方 PDF 放入 local/pilagatti.pdf，Springer 独立表页保存为 local/table3.html 和 local/table4.html），以及 `python -m performance316l.ni60 "<原始 PDF>"`。指标和压缩逐点结果已附。结果状态为回顾性开发。 [中文报告](research_report_zh.md)
