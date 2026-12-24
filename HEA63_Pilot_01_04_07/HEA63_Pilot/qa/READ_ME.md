# 交付前检查

仅含离线软件核查。使用 Python 3.12，未在本环境安装 COMSOL，未运行 6.3 编译器、求解器或取得实验结果。check_mcp 的 STDIO_OK 指 MCP 协议测试与拒绝错误请求。首次实际计算必须执行 S00。输入文件在 inputs/LOCK.sha256，物性表回读见 inputs/material_check.csv 和 inputs/readback.csv。原件摘要见 docs/A63_thermal_report.pdf。

scripts/selftest.py 和 scripts/test_evidence.py 仅测试状态判定与读取器。后者在临时目录写入人工测试数据，退出自动清理，不向本项目 jobs、exports 或 reports 写结果。scripts/check_source.py 以独立求积验证理想受光权重和功率。都不能替代 COMSOL 的数值验证。
