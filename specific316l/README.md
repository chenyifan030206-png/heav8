# 316L 专项工艺学习

`data/` 为逐行可追溯的数值事实，来源权利受限的全文、补充文档和官方权重留在本地。只有回溯性开发评价。详见 [来源](source_registry.csv)、[方法和单位](method_notes.md)、[中文报告](research_report_zh.md)。

从仓库根目录用 Python 3.12 运行。采用 numpy 2.5.5、pandas 2.2.3、scipy 1.18.1、scikit-learn 1.9.1、xgboost 3.4.1、TabPFN 10.3.0 与 torch 2.9.1+cpu。Windows 单线程数值后端。

```text
python -m specific316l.extract "<Ye 原始 PDF>"
python -m specific316l.extra "<Xu 原始补充 DOCX>"
python -m specific316l.run main
python -m specific316l.run curves
python -m specific316l.run tab
python -m specific316l.secondary
python -m specific316l.finalize
python -m unittest specific316l.test_specific -v
```

建好 `specific316l/local` 后运行。数值 CSV 已登记，重跑模型无需重新从 PDF 抽取。 `secondary` 复用同级阶段工作树下的已核 AIMEN Testing.zip 与仓库跟踪的 SS316L45 表。TabPFN 使用仓库主工作目录内校验过的 Fast 权重。模型、数据和结果均独立于冻结分支。压缩的逐点与调参 CSV 可以标准 gzip 解压；保留训练配方与外测配方的对账键。

InstSci 复用已安装版本执行 DOI publisher queue。S01 的运行时 OA fetch 因未配置 Unpaywall 邮箱在进入取件前退出，随后采用可读的公开出版社正文获取公开行。S10 的 Springer 正文已取得并核实基板；其 Figshare 链接和替代域均返回 403，原始表未取得。访问状态属于本次尝试，不等于出版社能力判定。
