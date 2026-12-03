# Phase I-F3 复现

从本工作树根目录运行。详见 `reports/unified_model_interface.md`。依赖版本与 I-F2 科学运行环境一致。

```text
python -m unittest phase1f3.test_phase1f3 -v
python -m phase1f3.diagnostics
python -m phase1f3.prior_run
python -m phase1f3.basis_run
python -m phase1f3.synthetic_run
python -m phase1f3.real_run --parent "<现有 HEA_v8 主工作树>" --tabpfn
python -m phase1f3.summarize
```

已有 DEV 文件、公开拉伸原始文件及官方模型权重复用 I-F2、I-E 入口。无外部权重的情况下可省略 `--tabpfn` 复现其余对照。所有外部 PDF 与真实逐条预测保留本地。冻结协议原始字节包含在 Git。配置与 Python 中的显式条件共同记录此次固定开发预算。
