# 最小 PAAT-PFN 设计与复现

**目标。** 在相同强塑性标签定义、相同构件层级与兼容制造工艺下，测试来源的局部响应形状能否帮助 4/8 个目标工况的适配。实际运行分别建模 YS、UTS 和 EL。工艺质量和几何是成形观测，显微组织与热史属于材料状态，硬度是压入响应，拉伸标签来自真实拉伸。

**固定数值。** 种子 419、1423、2339、3761、5261。留出 8 组以外的所有工况作为每个种子的统一测试集。4-shot 只取其中前 4 组。独立 GP 使用 Matérn 3/2（尺度 1.5、噪声方差 0.08、无优化）。独立 TabPFN 使用两路上下文集成。来源分别拟合 GP 或 TabPFN。对照包括普通残差迁移、绝对来源概率加权、锚点无回退、锚点概率加权以及 RGPE 点预测复现。RGPE 用固定核 GP、128 后验抽样、训练组留一预测，平分排名并列并使用原响应单位合成。它是本地可重复的排名加权实现，未复制原 HPO 框架的全部优化、采样和预处理设置。特别地，秩相同可以掩盖绝对偏移。

**输入。** LDED 原始工艺量为功率、速度、有效光斑、实际送粉，AIMEN 加策略哑列。物理坐标为线能量、单位长度送粉、光斑相互作用时间和功率密度的对数。Ti 表 1 诊断用功率、速度、层厚、搭接间距（hatch）及热处理。其替代坐标用体积能量密度和速度的对数保留热处理，缺实测光斑。不同路线之间不调用迁移。坐标是代理描述，未估计真实吸收能量、熔池稀释或热史。

## 公开实现核验

| 代码 | 本轮核验 | 权重、运行与复现 |
|---|---|---|
| [Rockou/MFTabPFN](https://github.com/Rockou/MFTabPFN/tree/34bee8546c804b727d01a5239b5db48796bbd8ea) | Apache-2.0。冻结低保真 TabPFN 加轻量高保真编码器（RCNN/MLP）和可训练尺度 | 官方 TabPFN v2.2.1 基权重。上游建议 Python 3.11、CUDA PyTorch 2.7.1 cu126、GPU，示例 A6000，依赖见 requirements1.txt。上游入口 Test_example/Toy_M.py，未运行其微调 |
| [Prior Labs TabPFN](https://github.com/PriorLabs/TabPFN/tree/45e2cdc783a0f9ba43e9f8b493999c8f3a7ddc33) | Apache-2.0 代码。表格上下文 Transformer | [官方 3.5 Fast 检查点与模型许可证](https://huggingface.co/Prior-Labs/tabpfn_3_5)。本机 CPU TabPFN 10.3.0、PyTorch 2.9.1+cpu，SHA-256 14e0b81285bca7a6d1ef121169f27f651f76dff49cad6c0b8779d5c836018550。权重采用单独的非商业许可 |
| [RGPE](https://github.com/automl/transfer-hpo-framework/tree/60a2146c53b2489015576878946ec638d868d990) | GP 专家及目标留一秩损失加权，历史 HPO 软件环境 | 见上游代码和论文。无预训练神经网络权重。本轮用独立 NumPy/scikit-learn CPU 实现，未运行上游 HPO |

## 复现

Python 3.12，NumPy 2.5.5，SciPy 1.18.1，scikit-learn 1.9.1。命令从仓库根目录运行。

```text
python -m unittest phase1e.test_pilot -v
python -m phase1e.pilot --weights-root <已有官方权重的 HEA_v8 根目录> --real
```

`--real` 读取 `phase1e/local/Testing.zip` 和 `phase1e/local/Ti_oa.xml` 并校验 SHA-256。来源分别为 [Zenodo 文件](https://zenodo.org/records/8090777/files/Testing.zip?download=1) 和 [Europe PMC JATS](https://www.ebi.ac.uk/europepmc/webservices/rest/PMC11754831/fullTextXML)。省略 `--real` 单独执行合成检验。省略 `--weights-root` 只执行 GP 路径。各次重跑覆盖当前 Phase I-E 自身的 CSV，运行时间随机器变化。逐条预测写入本地，公开 CSV 提供逐种子指标及曲线源数据。
