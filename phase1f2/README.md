# Phase I-F2 复现

从仓库根目录运行。Python 3.12、NumPy 2.5.5、SciPy 1.18.1、scikit-learn 1.9.1、PyTorch 2.9.1 CPU。真实路径还使用 pandas 和 Phase I-B 已有 TabPFN 10.3.0 快速权重。阶段参数及种子见 config.json 和各入口。config.json 是发布清单；参数由对应脚本显式设定。合成模拟无需受限文献或权重。

```text
python -m unittest phase1f2.test_phase1f2 -v
python -m phase1f2.verify
python -m phase1f2.repair
python -m phase1f2.synthetic
python -m phase1f2.real --parent "<现有 HEA_v8 根目录>" --tabpfn
```

A0 新测试读取相邻 Phase I-F 工作树的原权重并核验其 SHA-256，缺失时明确登记。真实入口读取原 Phase I-E 下载的 AIMEN Testing.zip、Ti64 JATS 及 Phase I-B 本机 DEV 审计表。原始路径和内容不写回。公开 CSV 为合成与真实指标，逐预测及阅读 PDF 均在本地。时间字段依环境变化。
