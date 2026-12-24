# 交给本机 Codex 的 S02 修复指令

任务限于 HEA63_Pilot 的 S02 入口诊断。读取上级 AGENTS.md、docs/MODEL.md、reports/PILOT_REPORT.md、此目录 README.md、build.py、verify.py 和 run.py。以 9d4aa737cf6a3c044e643f1a1af19ab9c9ef7be9 为复现基准。完成真实求解、复开、判断及中文报告。不要只输出步骤。仅写新任务和报告，保留 29 个旧任务、原模板和 queue.csv。禁止启动 S03 或 01、04、07 正式任务。不得提高初温、调低验收下限、截断 T、变更 g 的原筛选或给环境加热。禁止把独立程序结果填入 COMSOL 验收。

## 操作约定

工作目录是有 bridge.py、jobs、qa 的 HEA63_Pilot 根。用原项目安装 mcp 的 Python 3.12。读取 qa/S02_halo.jsonl 第一条的 compiler 和 batch，确认本机真实安装路径。若当前 COMSOL63_HOME 未设，可按旧回执核实后在本进程中设置。核实 6.3.0.290、许可、余量及本项目无其他提交者。不要同时开两个求解桥。run.py 通过原项目 bridge.py 启动本地 STDIO 客户端，等效沿用 hea63pilot 的 preflight、inspect_job、submit、status。不要额外从已注册的 MCP 再提交一次。不要改桥、安全策略、许可证或历史 schema。

先运行以下命令。示例前缀 A01 如已占用，整轮换一个全新短前缀。使用自检和生成器即可，独立 SciPy 仿真无需在本机重复。

```powershell
python S02_fix/selftest.py
python S02_fix/verify.py
python S02_fix/run.py star A01
```

每个任务均分两步。第一条生成一个仅含 Build.java 的新目录。由你检查 Java 源码、任务参数、相对读写路径和打印的哈希，确认符合本任务后，原命令加 --execute 串行提交。不得用 --execute 覆盖旧任务。以下示例展示 star、local 和 local 的复开语法，实际顺序按下一节。

```powershell
python S02_fix/run.py star A01 --execute
python S02_fix/run.py local A01
python S02_fix/run.py local A01 --execute
python S02_fix/run.py local A01 --read
python S02_fix/run.py local A01 --read --execute
```

如果已由同一项目的已注册 MCP 按相同源文件提交，只使用 --audit-only 核对，复开任务加 --read。报告目录已存在时直接读取 report.json。中断先确认原进程和日志，勿重复提交。任务以 R02_前缀_变体 命名，复开另加 _read。退出码 2 且有 REJECT 报告代表数值拒收。缺文件、编译失败、批处理错误、未知表达式、导出失败或哈希异常单列为执行问题，先排查，不能当数值对照。

## 顺序和分支

1. star 只用 loadCopy 复开 jobs/S02_halo/result.mph，不重算。对照 qa/R02_A01_star/star_0.csv 和 star_1.csv。核实节点坐标、时刻和旧温度。缺原文件或极值并非节点时标注该点 INCONCLUSIVE，继续独立的入口对照。不得伪造星形邻域证据。
2. order 只把旧最高 BDF 阶数从 2 改为 1。time 再收紧容差和步长，作为后面所有空间修正的直接对照。二者保留原储热、冷料修正及同样的探针。若仅温度下冲导致拒收，留存报告，继续测试修正。若 time 已完全通过，先复开 time，同时仍跑 local 对照，优先选择能通过复核且改动更少的版本。time 和 order 通过均不能直接放行正式模型。
3. onset 先测 4 ms。对比 0.96 ms 和 2.56 ms 前后的接受步、两历史点和全域极值。检查网格纯直边四面体、温度一次形函数、物理量单位、弱式负号、热源非负、修正项实际生效。短窗初生体积极小，若仅体积积分不符，核查空间积分与截断解析值，记录未通过项后可继续 60 ms 诊断。若仍显著下冲，先做 full 和 time 对照再决定是否跑 local。若未知变量或求解失败，按 README 排错。
4. local 是 60 ms 的优先候选。保持 19650 自由度对应的原 halo 网格参数。核对实际自由度、最小质量和网格，不能凭设置假定网格完全相同。失败时跑 full 判别空间项。即使 full 通过也不选它生产。local 超界而 full 通过，先查看原节点邻域、极值移动、非线性收敛和耗散，再研究离散，不能反复放大修正直到通过。两者均失败就检查热容与出生项的积分阶次匹配、边界散热及激活支撑，保留失败并在 S02 停止。
5. local 通过后依次做 zero、cold、coldhalf、half。zero 关光等温。cold 沿用旧诊断，初始板、虚拟区、环境和夹具均 500 K，进料仍 293.15 K。coldhalf 单独减半步长上限。若任一硬门槛失败，不启动下一阶段。对 local、zero、cold、half 分别用 --read 生成复开任务并加 --execute 重算导出，核对原始值与极值位置。每个复开都在新目录另存一份 MPH，检查余量。
6. 做 band、fine、delta、narrow、wide 单因素诊断。先验收峰温、峰值时刻、1708/1675 K 穿越、entry0…5 热史与热输入，再做 extend。full 仅在需要量化过扩散时额外运行。用下式汇总，记录报告和日志。人工复核时要加入同时间网格对齐后的曲线偏差，特别核实 half 的实际时间步是否真的变小。

```powershell
python S02_fix/compare.py A01
```

7. 输出 reports/S02_REPAIR_A01.md，记录原始 commit、版本、每次 SHA、自由度、耗时、失败类型、峰值、最低值与坐标、能量、最大步长、拒绝步、两域耗散、热史与试验结论。所有操作均保留原始 logs。记录候选能否进入下一次独立的完整 4.8 s 单道验证。成功最多写 SHORT_WINDOW_REVIEWED。120 ms 也只跑了首道的 2.5%。本包不会执行 4.8 s，不能直接把 60 ms 改成 4.8 s，入口加密区没有覆盖第 1 道全长，且原 halo 的右端门控会切换到下一道。后续必须先复制模板、扩展沿道加密、锁定首道右端左极限、单独做时间和空间收敛及 2764.8 J、96 mm³ 验证。没有整道验收仍报告 S02 未完成。
