# HEA_v8 Phase I-B v1.1 研究报告

## 结论

**EXPLORATORY_NUMERIC_FAIL。** 四域五次 CV 的等域平均改善为 1.82%，门槛为 5%。当前数据只支持部分域得到收益，是否进入离线工艺窗口由锁定门槛判定。

| DEV域 | 拟合分组 | 五次CV中位改善 (%) | 主种子改善 (%) | 8组改善 (%) | 10组改善 (%) |
|---|---:|---:|---:|---:|---:|
| HEA25 | 25 | +0.00 | +5.93 | -0.39 | +0.00 |
| HEA16 | 16 | +7.40 | +8.35 | +1.25 | -0.59 |
| D02 | 15 | -2.63 | +4.26 | -3.79 | +0.00 |
| D04 | 13 | +2.49 | +12.64 | -0.11 | +11.25 |

## 锁定门槛

- **G0 PASS**。20 offline tests; 100 outer-fold executions; 45005 fit provenance checks; clean runtime OOF {'C0': 69, 'SELECT': 69}, max |delta| {'C0': 0.0, 'SELECT': 0.0}.
- **G1 FAIL**。Five-seed median per domain: {'D02': -2.6333, 'D04': 2.49043, 'HEA16': 7.40353, 'HEA25': 0.0}; equal-domain mean=1.81516
- **G2-8 FAIL**。Domain median gains: {'D02': -3.78624, 'D04': -0.11072, 'HEA16': 1.24902, 'HEA25': -0.38607}; equal-domain mean=-0.758503
- **G2-10 FAIL**。Domain median gains: {'D02': 0.0, 'D04': 11.24916, 'HEA16': -0.59298, 'HEA25': 0.0}; equal-domain mean=2.66404
- **G2 FAIL**。Both nested coverage and effect criteria apply per budget.
- **G3 INCONCLUSIVE**。Qualified single-track source not confirmed. D03 overlap status unresolved; D06/D08 unavailable unless separately audited. Retrospective effects: {'D03': -2.02536, 'D05': 0.0}
- **G3-D05 PASS_STRESS**。Five-seed median gain 0%; stress threshold -5%.
- **G4 REPORT_AVAILABLE**。90% interval coverage and estimability are reported by domain; incomplete or <75% pauses application.
- **M03 SPATIAL_BLOCKED**。Unverified raw XY axis, physical scale and origin mapping.
- **ACTIVE NOT_RUN_BY_PROTOCOL**。Requires both G1 and G2.

## 主种子配方级 OOF

| 来源 | 模型 | MAE (HV) | RMSE (HV) | pooled R² |
|---|---|---:|---:|---:|
| HEA25 | BASE | 69.001 | 95.607 | -0.3628 |
| HEA25 | C0 | 73.175 | 97.874 | -0.4282 |
| HEA25 | SELECT | 64.906 | 93.708 | -0.3092 |
| HEA16 | BASE | 37.311 | 44.713 | 0.7767 |
| HEA16 | C0 | 27.497 | 36.818 | 0.8486 |
| HEA16 | SELECT | 34.196 | 43.208 | 0.7914 |
| D02 | BASE | 1.809 | 2.342 | 0.6327 |
| D02 | C0 | 1.722 | 2.175 | 0.6830 |
| D02 | SELECT | 1.731 | 2.135 | 0.6945 |
| D04 | BASE | 11.570 | 13.673 | -0.0293 |
| D04 | C0 | 11.156 | 13.336 | 0.0207 |
| D04 | SELECT | 10.107 | 12.911 | 0.0822 |

全部模型和 5 套种子的实际数值见 [性能汇总](metrics.csv)。按分组报告误差，各域硬度载荷保持原始定义。主种子域内的相对效果、2,000 次配对 bootstrap 和 Fraw/F2 均可追溯。[配对效应](negative_transfer.csv) · [预算与覆盖](learning_curves.csv)

## 负迁移、辅助信息价值与不确定性

| DEV域 | ungated C1 vs C0 中位 (%) | C2 vs C0 中位 (%) | C2零权重 | SELECT回退BASE | C3相对无保护中位 (%) |
|---|---:|---:|---:|---:|---:|
| HEA25 | -4.26 | -1.90 | 13/25 | 21/25 | +5.40 |
| HEA16 | -61.54 | -8.98 | 8/25 | 13/25 | -6.73 |
| D02 | -56.77 | -13.53 | 10/25 | 20/25 | +9.86 |
| D04 | -3.95 | -0.66 | 6/25 | 17/25 | +4.54 |

C2 相较无保护级联在四域都缓解了退化，但相对 C0 的中位改善四域均为负。C3 与其无保护变体相比也存在域间差异。SELECT 在外折的选择次数为 {'BASE': 71, 'C2': 29}。回退比例与预测效益分别报告。

实测中间量的 O1/O2 分析用于沉积后条件预测。HEA25 的 O1 GP 和 O2 GP 中位改善分别为 +28.22% 和 +5.66%，参照固定直接 GP。其余三域的相同 GP 对照没有给出一致改善。D04 加入实测孔隙条件的结果列在配对表。这里只估计条件预测性能。

原始观测 GP 区间、上游独立任务抽样的条件级联 Monte Carlo 及全流程交叉拟合残差区间分别登记。残差区间的覆盖只是回顾性估计，尤其要同时检查区间宽度。[覆盖率、区间宽度与 Winkler 分数](uncertainty.csv)

| DEV域 | SELECT 90%残差区间覆盖 | 平均宽度 (HV) |
|---|---:|---:|
| D02 | 15/15 | 13.34 |
| D04 | 13/13 | 58.36 |
| HEA16 | 16/16 | 279.72 |
| HEA25 | 22/25 | 325.99 |

## 独立来源复核

两个复核域均在 DEV 哈希冻结后按照固定算法运行各 25 个外折。D03 仍缺单道归属证据，D05 是内壁旋转域。D06、D08 的订阅原件未能核验，所以 G3 无合格新单道来源。该复核估计的是各来源内的泛化表现。

| 来源 | 配方组 | 五次CV中位 SELECT 改善 (%) |
|---|---:|---:|
| D03 | 25 | -2.03 |
| D05 | 13 | +0.00 |

D09 的五输入混合成分压力域和 D10 的 36 行实测直接硬度压力域完成主种子复核。D10 未使用 164 条合成记录，也未将腐蚀电流作为几何辅助量。

## 完整性、复现与附件

- 原始锁定协议哈希为 `c1232a8fe1716c14cff15d0ded6338f02656df76dbe2418075492472cb5bf07a`。DEV 冻结提交为 `7a5f9aa253a906b3fdd97255e7e26f7fab5703e1`。
- 清洁环境复现与组来源检查见 [validation.json](validation.json)。核对了主种子 C0、SELECT 各 69 条预测。
- 1,945 个作业记录落盘，包含诊断性烟雾测试、精确子集重用和清洁复现。原始调参 326,820 条、拟合审计 577,563 条。完整 OOF、成功及失败候选、哈希、源 CSV 与 8 幅图保存在本机交付目录。
- 20 次硬度置乱和 20 次辅助标签置乱的全部复核运行保存在本机，置乱结果不作为 G1–G4 的筛选输入。
- 主动学习回放按 G1/G2 失败标为 NOT_RUN_BY_PROTOCOL。M03 因坐标语义未核实标为 SPATIAL_BLOCKED。D07 缺逐工况可追溯测量表，没有以回归或图面推测数值。

[来源和语义](source_semantics.csv) · [工程与阻塞](limitations.md) · [执行账本](run_ledger.csv) · [确认开放日志](confirm_open_log.json)

## 负迁移次数与置乱对照

| DEV域 | C1负迁移 | C2负迁移 | C3无保护负迁移 | C3带回退负迁移 | HV置乱的SELECT改善 (%) | 辅助置乱的C2改善 (%) |
|---|---:|---:|---:|---:|---:|---:|
| HEA25 | 2/5 | 0/5 | 2/5 | 0/5 | +0.00 | +4.17 |
| HEA16 | 4/5 | 5/5 | 1/5 | 2/5 | +0.00 | -24.63 |
| D02 | 5/5 | 3/5 | 4/5 | 0/5 | +0.00 | -25.57 |
| D04 | 2/5 | 1/5 | 3/5 | 0/5 | +0.00 | -8.78 |

负迁移以相对 C0 的改善低于 −5% 计。置乱结果是每域各 20 次的中位数，完整分布保存在本机。
