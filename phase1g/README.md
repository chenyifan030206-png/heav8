# Phase I-G 复现

从工作树根目录运行。Python 3.12，NumPy 2.5.5、SciPy 1.18.1、pandas 2.2.3、scikit-learn 1.9.1、openpyxl 3.1.5。复用前序官方 TabPFN 和 AIMEN Testing.zip。下载物、逐点预测以及方法 XML 均留在 local。

```text
python -m phase1g.fetch
python -m phase1g.data
python -m phase1g.analysis --parent "<HEA_v8 原始目录>"
python -m phase1g.extra_aux
python -m phase1g.mechanics --parent "<HEA_v8 原始目录>"
python -m phase1g.summary
python -m unittest phase1g.test_phase1g -v
```

`analysis` 和 `mechanics` 支持 `--no-tabpfn`。AIMEN ZIP 必须放在原 I-E 并列工作树位置。Luo 数据默认下载小型表格，不下载监测文件。配方级指标对应已有 DEV。
