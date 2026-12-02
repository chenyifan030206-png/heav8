# Phase I-B v1.1 本地复现

本阶段以 Phase I 提交 `382e94c4c530749b9ec3b98137340b30b1fa482e` 的已核验数据、TabPFN 官方模型清单与 CPU 版本构造为依据。本研究提交的协议逐字节对应正式 v1.1。V3 的文献证据继承自 `73e6ec75f4f31afedb19792c59fad8fbee9ca6f1`。新模型单独在 `heav8_phase1b`，旧结果和代码原样保留。

本地 Python 3.12.14。数值阶段使用继承的 `requirements-tabpfn.lock`。文献数据读取另外使用 PyMuPDF 2.2 和 python-docx 1.2.0。PyMuPDF 的正文几何读表和缓存线性文本读表逐格比对，DOCX 用 XML 与 python-docx 双核验。所有受限文献、原始观测行和详细预测仅留本机。

```powershell
$heaRoot = 'C:/Users/user/Desktop/科研小论文/heav8'
$python = Join-Path $heaRoot '.venv-tabpfn/Scripts/python.exe'
# 在算法 worktree 的根目录运行，另在 Python 路径配置上述两项读表依赖。
& $python -m heav8_phase1b audit --parent $heaRoot
& $python -m heav8_phase1b benchmark --parent $heaRoot --workers 6
foreach ($stage in 'learning','calibrate','sensitivity','pressure','target-permute','aux-permute') {
    & $python -m heav8_phase1b $stage --parent $heaRoot --workers 6
}
& $python -m heav8_phase1b freeze --parent $heaRoot
& $python -m heav8_phase1b confirm --parent $heaRoot --workers 6
& $python -m heav8_phase1b report --parent $heaRoot
```

同名运行按照不可变作业表逐文件写入，完成的作业可恢复；输入哈希、任务数量或配置不一致时拒绝复用。精确相同子集产生的学习曲线重复使用相同拟合并保留订单和引用。在干净依赖环境中另执行 `reproduce --seeds 42`，使用 `heav8_phase1b.validate.validation` 对齐主种子配方 OOF。离线 CI 测试不需要原始受限材料或 TabPFN 权重。

阶段 3 冻结文件将 DEV 源、配置、已完成结果和代码提交关联。确认工作读取前核验其哈希。确认域仍在自身数据内按同一算法运行嵌套交叉验证。M03 或主动学习的条件不满足时记录对应阻塞。

汇总与图件为暂定科研报告格式。方法核验采用科学统计与可视化检查清单。[Scientific Agent Skills](https://doi.org/10.48550/arXiv.2609.00065)
