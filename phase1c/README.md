# Phase I-C 复现与文件索引

在本工作树根目录，用 Phase I-B 曾验证的 Python 环境运行以下命令。parent 指向包含原始 Phase I 项目、本地文献与冻结 Phase I-B 工作树的项目根目录。

```powershell
python -m heav8_phase1c --parent 'C:/Users/user/Desktop/科研小论文/heav8'
python -m heav8_phase1c.figures
python -m unittest heav8_phase1c.test_diagnostics -v
```

前一步验证原始协议 Git blob 与历史工作树的字节哈希，避免 Windows 换行产生误判。验证以后只读冻结 Phase I 和 Phase I-B 文件。本轮固定补跑使用旧 F1 和相同的五套外折。SS316L45 沿用冻结 SS-raw，原数据缺少可构造 F1 的质量送粉字段。L4 只转录已有 OOF，未用新目标作 TabPFN 重训或筛选。原始逐道评价保存在被排除的 `phase1c/local`。普通 CI 只跑无需受限文件的单元测试。

主件为 [科研报告](reports/phase1c_research_report_zh.md)。其余交付含模型逐种子指标、五种子稳定性、重复波动、配对信息增益、置乱分布、设计点位、设计指标、文献预检和实验测量计划。三幅图各有同行 CSV。两篇开放获取 PDF 保留在本地，公开记录包含核验哈希。
