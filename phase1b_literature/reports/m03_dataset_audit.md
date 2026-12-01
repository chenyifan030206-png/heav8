# M03 正式全文与空间硬度数据审计

论文为 Chechik 等的 Materialia 26 (2022) 101643，DOI 10.1016/j.mtla.2022.101643。V2 正式归档采用 Warwick 的 12 页出版版，内部印记确认 CC BY 4.0。SHA-256 为 `d270b7e96be1aedf76ffb9ebd317d84bfa0d7acd978bdb1aa0a05339a3196644`。White Rose 路线在主流程遇到超时，独立公开 HTTP 探测取得 13 页带仓储封面的出版版，SHA-256 为 `5bccc59a9e3e02b6370aa91f2246597844ca9fa94f95f12300448d44e08cc7fd`。两份副本对应同一 DOI。 [Warwick 存档](https://wrap.warwick.ac.uk/id/eprint/172485/) · [White Rose 存档](https://eprints.whiterose.ac.uk/id/eprint/194034/)

论文的 Data availability 指向 Zenodo 6451775。下载了 README、Hardness.zip、Figures.zip、DSC.zip 和 Thermal_Field_Calculation.zip，经实际字节数和 Zenodo MD5 核验，同步登记本地 SHA-256。仓储声明 CC BY 4.0。EBSD.zip（约 420 MB）及 Coaxial_Monitoring.zip（约 17 GB）本轮只核对仓储文件记录，硬度专项所需原始文件已取得。 [Zenodo 记录](https://zenodo.org/records/6451775) · [附件哈希清单](../manifests/supplementary_manifest.csv)

## 原始压痕表

使用 ZIP 成员直接读取 8 张硬度表，未改动原始数据。7 张 UTF-16 表以 tab 分隔，Tri1 是逗号分隔文本。数据字段含试件、行号、测试点、测量方式、物镜、相对起点的 X/Y、HV 和压痕对角线。试件名在首行出现，后续多数行留空，应以文件和区块上下文追溯。坐标属于测量文件及对应截面，跨试件或截面拼接前需核对原点和轴向。

| 原始文件 | 压痕记录 | 对应测量 |
| --- | ---: | --- |
| 1hatch.csv | 36 | 1 道宽墙体 YZ |
| 2hatch.csv | 52 | 2 道宽墙体 YZ |
| 3hatches.csv | 68 | 3 道宽墙体 YZ |
| 4hatch.csv | 84 | 4 道宽墙体 YZ |
| 6_hatches.csv | 136 | 6 道宽墙体 YZ |
| 8hatch.csv | 176 | 8 道宽墙体 YZ |
| Triangle/Rect1.csv | 184 | 三角棱柱 YZ |
| Triangle/Tri1.csv | 142 | 三角棱柱 XY |
| 合计 | 878 | 8 张压痕表 |

## 工况映射与可用性

- 正文 §2、表 1–2 和图 1 记录固定 IN718 粉末与 IN718 基体，以及 BeAM Magic 2.0、0.7 mm 光斑和氩气流量。六个墙体的名义输入均为 300 W、2,250 mm/min、道间距 400 μm、层步进 200 μm、送粉 6–6.5 g/min，差异主要是每层道数和壁厚。两种三角棱柱扫描策略为 275 W、2,000 mm/min、350 μm、225 μm 和 6.5–7.5 g/min。表中送粉为范围，未给每个试件实际精确值。
- Vickers Durascan 70，1 kgf，15 秒。墙体 Y/Z 步长分别 0.25/0.75 mm，棱柱网格 1 mm。六个墙体文件可按道数匹配正文。Zenodo README 将 Rect1、Tri1 标为同一棱柱的两个截面，文件名未单独编码两种扫描策略。另制 DSC 墙体和图 6 的汇总系列应分开辨认。图源数据不能重复作为独立压痕计数。
- `Hardness.zip` 含实测空间标签。图源 CSV 有实测汇总数据，热场归档含计算模型与脚本，二者用途不同。878 个压痕是试件内相关测点。公开原始压痕表能按六个墙体和一件棱柱来源追踪，整项研究的试件独立性、第二棱柱的原始坐标和策略归属仍需核对。
- 该资料可作为 IN718 空间硬度的外域候选，按构件及截面分组。论文是多层 DED，包含单道宽多层墙体，而冻结 Phase I 是单道熔覆。共同的名义工艺变量在六个墙体上几乎固定。没有按 878 条独立工艺样本登记，也未提取标签用于模型选择。 [正式 PDF 与实测方法](https://wrap.warwick.ac.uk/id/eprint/172485/) · [原始数据与文件说明](https://zenodo.org/records/6451775)
