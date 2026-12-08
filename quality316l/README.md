# 316L 质量可行域复现

基准为 PR #17 的 `bd8c7a5f9661a10ad7f00b89ba9f41bde87fd009`。分支配置先于数值结果提交。各响应独立拟合。历史三变量变换与回放原结果保留。

```bash
python -m pip install -r requirements.lock
python -m quality316l.run
python -m quality316l.cuczr
python -m pytest --import-mode=importlib -q quality316l/test_quality.py performance316l/test_replay.py
```

`python -m quality316l.cuczr --xml /path/to/publisher.xml` 从通过 SHA-256 校验的开放出版 XML 重建表格。已发布 CSV 也可直接复现 CuCrZr 对照。所有数据及模型均属于开发诊断。详见[中文报告](research_report_zh.md)、[数据清单](dataset_registry.csv)和[增量审核](algorithm_increment_assessment.md)。
