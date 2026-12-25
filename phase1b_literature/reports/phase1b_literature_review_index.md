# HEA_v8 Phase I-B 逐篇复核索引

[V3 全文精读索引](literature_evidence/README.md) · [V3 获取报告](v3_download_report.md)

## 清单与阅读顺序

1. D01–D10 为优先数据来源。先读 D01 表 3–4、D09 表 1–6、D10 表 2 与生成数据章节。D02–D05 与 D07 已取得出版版。D03 已核验出版社附件。
2. A01–A13 为优先算法来源。级联与小样本先读 A03、A04、A01，再对照 A02 的不确定性、A06 的组织模态与 A13 的主动学习质量门控。A09、A10、A12 为经核验的 arXiv v1 投稿稿。
3. M01–M08 补工艺—组织—性能机制与可提取试验证据。C01–C06 用于建立比较背景，C04 已获可核验全文。

[论文清单](../manifests/literature_manifest.csv) · [数据可用性](../manifests/dataset_availability_audit.csv) · [算法证据](../manifests/algorithm_availability_audit.csv) · [补充材料](../manifests/supplementary_manifest.csv) · [下载记录](download_report.md) · [未下载 DOI](../missing_dois.txt)

## 候选验证来源

- 保留 D10 表 2 的 36 个实测工况作为跨材料外部验证候选。仅记录来源、变量和工况数量。锁定新协议前需澄清搭接与试片独立性，文件中未导出逐工况标签。单独查明用固定送粉条件得出的结论能否迁移。 [D10 期刊全文入口](https://www.surface-techj.com/CN/10.16490/j.cnki.issn.1001-3660.2026.20.011)
- A03 的新配方 No.16 和 No.13 同配方的独立试制 No.17 可保留为两个不同验证角色。No.17 与 No.13 共配方，必须在按配方独立验证时成组解释。暂未导出响应。 [A03 原文](https://doi.org/10.3390/ma19173793)
- D09 是跨域候选，混粉率与倾角是设计变量，送粉记录是设备转速。D01 与冻结 HEA25、HEA16 的 P-v 工况不重合，尚需确认试件及批次独立性。 [D09 原文](https://doi.org/10.3390/coatings14091103) · [D01 原文](https://doi.org/10.1016/j.mtcomm.2024.108615)

## 37 篇索引

- D01 Parameters optimization for laser-cladding CoCrFeNiMn high-entropy alloy layer based on GRNN and NSGA-II · `ACQUIRED_VERIFIED`. [DOI](https://doi.org/10.1016/j.mtcomm.2024.108615)
- D02 Multi-objective optimization of processing parameters for blue laser cladded CoCrFeMnNi high-entropy alloy coating · `ACQUIRED_VERIFIED`. [DOI](https://doi.org/10.1016/j.optlastec.2026.115680)
- D03 Balancing height, dilution and hardness in FeCoCrNiAl–Cr₃C₂ composite coatings via small-sample multi-objective optimization. · `ACQUIRED_VERIFIED`. [DOI](https://doi.org/10.1016/j.matlet.2026.140165)
- D04 Optimizing laser cladding process parameters for transformation-induced plasticity FeMnCoCr high entropy alloy: A multi-objective approach · `ACQUIRED_VERIFIED`. [DOI](https://doi.org/10.1016/j.surfcoat.2024.131536)
- D05 Multi-response multi-parameter optimization of CoCrFeNiMo0.2 HEA coatings prepared by internal laser cladding and tribological behaviors · `ACQUIRED_VERIFIED`. [DOI](https://doi.org/10.1016/j.mtcomm.2024.109643)
- D06 A multi-objective optimization of laser cladding processing parameters of AlCoCrFeNi2.1 eutectic high-entropy alloy coating · `MISSING`. [DOI](https://doi.org/10.1016/j.optlastec.2023.110302)
- D07 Multi-criteria optimization of processing parameters in laser cladding of Al0.5CoCrFeNiNb0.5-Si0.1 high entropy alloy coating · `ACQUIRED_VERIFIED`. [DOI](https://doi.org/10.1016/j.jmrt.2025.02.239)
- D08 Rapid optimization of iron-based alloy laser cladding process based on orthogonal experiment and machine learning for Q345 · `MISSING`. [DOI](https://doi.org/10.1016/j.optlastec.2024.112086)
- D09 Optimization of Laser Cladding Parameters for High-Entropy Alloy-Reinforced 316L Stainless-Steel via Grey Relational Analysis · `ACQUIRED_VERIFIED`. [DOI](https://doi.org/10.3390/coatings14091103)
- D10 机器学习驱动激光熔覆Stellite-6熔覆层工艺参数设计：显微硬度与耐腐蚀性能协同提升 · `ACQUIRED_VERIFIED`. [DOI](https://www.surface-techj.com/CN/10.16490/j.cnki.issn.1001-3660.2026.20.011)
- M01 Experimentally validated predictions of thermal history and microhardness in laser-deposited Inconel 718 on carbon steel · `ACQUIRED_VERIFIED`. [DOI](https://doi.org/10.1016/j.addma.2019.03.019)
- M02 Influence of cooling rate on microstructure, dislocation density, and associated hardness of laser direct energy deposited Inconel 718 · `MISSING`. [DOI](https://doi.org/10.1016/j.surfcoat.2024.131575)
- M03 Hardness variation in inconel 718 produced by laser directed energy deposition · `ACQUIRED_VERIFIED`. [DOI](https://doi.org/10.1016/j.mtla.2022.101643) [M03 空间硬度审计](m03_dataset_audit.md)
- M04 Synthesis, microstructure and phase analysis of laser cladded N i C r M o F e A l S i high entropy alloy · `ACQUIRED_VERIFIED`. [DOI](https://doi.org/10.1016/j.jmrt.2025.12.092)
- M05 Design of process parameters for laser cladded high entropy alloy coatings on deep ground component surface based on machine learning collaborative performance improvement · `ACQUIRED_VERIFIED`. [DOI](https://doi.org/10.1016/j.matchar.2026.116265)
- M06 Applying multi-sensor fusion strategy for enhanced predictions of clad hardness and dilution in laser hot-wire cladding process by an ensemble machine learning model · `MISSING`. [DOI](https://doi.org/10.1016/j.jmapro.2024.11.052)
- M07 Thermal-microstructure prediction and process optimization in laser directed energy deposition of Ti–6Al–4V alloy using multiscale physics and surrogate modeling · `ACQUIRED_VERIFIED`. [DOI](https://doi.org/10.1016/j.jmrt.2026.06.241)
- M08 A monitoring framework for predicting laser directed energy deposition property · `MISSING`. [DOI](https://doi.org/10.1016/j.ijmecsci.2025.110861)
- A01 Leveraging multi-task learning regressor chains for small and sparse tabular data in materials design · `ACQUIRED_VERIFIED`. [DOI](https://doi.org/10.1088/2632-2153/adae53)
- A02 Accurate and uncertainty-aware multi-task prediction of HEA properties using prior-guided deep Gaussian processes · `ACQUIRED_VERIFIED`. [DOI](https://doi.org/10.1038/s41524-025-01811-2)
- A03 Physics-Informed Cascaded Learning for Predicting and Optimizing Geometry and Quality in Laser Cladding Repair of Carburized Gear Steel · `ACQUIRED_VERIFIED`. [DOI](https://doi.org/10.3390/ma19173793)
- A04 Multi-target regression via input space expansion: treating targets as inputs · `ACQUIRED_VERIFIED`. [DOI](https://doi.org/10.1007/s10994-016-5546-z)
- A05 Multitask learning via task embeddings for glass property prediction with improved sample efficiency · `ACQUIRED_VERIFIED`. [DOI](https://doi.org/10.1016/j.commatsci.2025.114407)
- A06 Contrastive learning based on hierarchical graph of microstructures through directed energy deposition process to establish process-structure–property relationship via autoencoder · `ACQUIRED_VERIFIED`. [DOI](https://doi.org/10.1016/j.matdes.2024.113115)
- A07 Hierarchical machine learning driven process optimization of laser directed energy deposition for AlSi10Mg alloy by simultaneously minimizing porosity and pore area · `ACQUIRED_VERIFIED`. [DOI](https://doi.org/10.1016/j.jallcom.2026.187906)
- A08 Laser cladding process optimization via multimodal generative prediction and reinforcement learning · `MISSING`. [DOI](https://doi.org/10.1016/j.jmapro.2026.01.004)
- A09 Nonstationary and Sparsely-Correlated Multioutput Gaussian Process with Spike-and-Slab Prior · `PREPRINT_VERIFIED`. [DOI](https://doi.org/10.1287/ijds.2023.0022)
- A10 On Negative Transfer and Structure of Latent Functions in Multioutput Gaussian Processes · `PREPRINT_VERIFIED`. [DOI](https://doi.org/10.1137/21M1436816)
- A11 A multi-output Gaussian process regression with negative transfer mitigation for generating boundary test scenarios of multi-UAV systems · `ACQUIRED_VERIFIED`. [DOI](https://doi.org/10.1016/j.rineng.2025.107366)
- A12 Federated automatic latent variable selection in multi-output Gaussian processes · `PREPRINT_VERIFIED`. [DOI](https://doi.org/10.1016/j.patcog.2025.112410)
- A13 Quality-controlled active learning via Gaussian processes for robust structure–property learning in autonomous microscopy · `ACQUIRED_VERIFIED`. [DOI](https://doi.org/10.1038/s41524-026-02248-x)
- C01 Machine learning in directed energy deposition: A systematic literature review · `MISSING`. [DOI](https://doi.org/10.1016/j.jmapro.2026.07.081)
- C02 Machine learning based process optimisation in laser metal deposition: A systematic review · `ACQUIRED_VERIFIED`. [DOI](https://doi.org/10.1016/j.sciaf.2025.e03169)
- C03 Machine learning assisted hardness prediction and experimental verification of laser cladding coatings · `MISSING`. [DOI](https://doi.org/10.1016/j.mtcomm.2025.112551)
- C04 In context learning foundation models for materials property prediction with small datasets · `ACQUIRED_VERIFIED`. [DOI](https://doi.org/10.1038/s41524-026-02089-8)
- C05 Machine Learning-driven optimization of laser cladding: Enhancing process efficiency and cladding quality · `MISSING`. [DOI](https://doi.org/10.1007/s00339-026-09601-3)
- C06 Machine learning assisted prediction and optimisation of quality for laser directed energy deposition · `MISSING`. [DOI](https://doi.org/10.1080/17452759.2026.2737563)

本轮仅整理文献及可用性证据。未训练新模型，候选验证标签未用于算法选择。
