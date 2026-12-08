# 316L 第二轮复现

基准为 PR #15 的 `283d0cdd54889361e81ebd2263a99457f00ba3eb`。沿用其已审计 CSV 与唯一配方角色。按仓库根目录执行，Python 3.12，numpy 2.5.5、pandas 2.2.3、scipy 1.18.1、scikit-learn 1.9.1。无需论文全文、权重或联网。

```text
python -m structured316l.audit
python -m structured316l.tensile
python -m structured316l.run
python -m structured316l.paired
python -m unittest structured316l.test_model specific316l.test_specific -v
```

结果中 `full` 与 shot -1 表示使用完整外折训练池；学习曲线逐折共享外测集合和嵌套训练前缀。压缩逐点、搜索表用 gzip 解压。第一轮异常与修订后数值分别保留。来源页的本地 HTTP 回执以及版权正文不提交。 [研究报告](research_report_zh.md) · [数学和修订](method.md) · [来源审计](source_registry.csv)
