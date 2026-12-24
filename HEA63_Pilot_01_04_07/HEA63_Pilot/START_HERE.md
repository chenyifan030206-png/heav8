# 在实验室电脑启动 01、04、07

这是 Codex 仿真指令与建模工作包，包含已计算的材料表。没有预先求解的 COMSOL 模型。解压到可写的短路径，例如 D:\HEA63_Pilot。请打开直接含有 AGENTS.md 的那一层目录。无需下载前两份压缩包或安装 Thermo-Calc。

## 1. 先核对环境

需要已授权且可批处理的 COMSOL Multiphysics 6.3、Java 模型编译工具、本机 Codex、Python 3.12。若之前的 hea63 仍指向老目录，给新版起独立名称 hea63pilot。下例只需配置一次。桥能执行受信任 Java 模型，使用普通用户账户，不提交来源不明的源码。

在本项目根目录打开 PowerShell，将 home63 改成自己的安装位置。两个 Test-Path 应均为 True。如有安装差异，请让 Codex 按 6.3 本机安装日志和 bin 目录调整。

```powershell
$root = (Get-Location).Path
$home63 = 'C:\Program Files\COMSOL\COMSOL63\Multiphysics'
Test-Path (Join-Path $home63 'bin\win64\comsolcompile.exe')
Test-Path (Join-Path $home63 'bin\win64\comsolbatch.exe')
py -3.12 -m venv .venv
$py = Join-Path $root '.venv\Scripts\python.exe'
$bridge = Join-Path $root 'bridge.py'
& $py -m pip install -r requirements.txt
$env:COMSOL63_HOME = $home63
& $py scripts\selftest.py
& $py scripts\check_source.py
& $py scripts\check_mcp.py
codex mcp list
codex mcp add hea63pilot --env "COMSOL63_HOME=$home63" -- $py $bridge
codex mcp get hea63pilot
```

若通过图形设置配置，选择 STDIO，命令为本项目 .venv\Scripts\python.exe 的绝对路径，参数为本项目 bridge.py 的绝对路径，设置 COMSOL63_HOME。已有 MCP 能正常调用项目桥时不用再次添加。Linux 采用实际 bin/comsol compile 和 bin/comsol batch，虚拟环境为 .venv/bin/python。若安装源没有指定 mcp 版本，使用兼容的官方 1.x 版本，重测并记录。

## 2. 重新打开项目，把下面这段发给 Codex

> 请先完整读取根目录 AGENTS.md 及指定附件，使用本项目的 hea63pilot 本机 MCP 和 .venv。先过 S00 到 S03。请在本机基于 Geometry.java.in 和 6.3 API 主动完成 Pilot.java.in 的瞬态模型、材料域、热源、激活、求解与真实数据导出。依次运行 01、04、07 名义组和 6 次收敛复算，通过后再跑另外 10 套材料的三件对照。严格按 inputs/queue.csv 逐个登记，边运行边检查。若有可修复的错误，保留日志后修复重跑。不能把自测、模板或旧结果当作成功。最终提交中文首轮报告和下一轮建议，停止在这三个工况。

## 3. 怎样看进度

- 首先查看 reports/status.md 和 reports/issues.json。首次运行显示 NOT_RUN。0/39 是未求解的初始状态。
- 39 次由 33 个基准分辨率情景和 6 次收敛对照组成。材料预览、几何预览、小算例及重试另计。前 9 次中出现未收敛时应暂停扩大算量。
- 结果保存在 jobs、exports、reports。请保持运行桥及本机 Codex 会话在线。中断后先检查日志和实际进程，不直接重复提交。
- 本包代码适配实际 6.3 由本机 Codex 执行。现有 S00、材料和几何入口不等于完整求解器。程序不会在解压时自动运行。若只需核对材料，读 docs/A63_thermal_report.pdf 与 materials/A/nominal。
- archive 中的十件计划及 CALPHAD 来源只用于追溯。不要在先导项目中运行归档下的旧重算脚本或引用其操作说明。复现热力学时先读 archive/README.md。
