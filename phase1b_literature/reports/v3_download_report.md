# Phase I-B V3 全文获取与科研证据报告

工作基准为 V2 提交 `fa68f3a6f1fcae24ae8b7ddd954e0c771b5dca1e`。本轮核验截至 2026-12-02（北京时间）。[Draft PR #2](https://github.com/chenyifan030206-png/heav8/pull/2)

## 正式入库和可阅读范围

| 37 篇 DOI | 数量 | 判定 |
| --- | ---: | --- |
| 已核验出版版 PDF | 23 | V2 已有 10，V3 新增 13 |
| 已核验接受阶段全文 PDF | 1 | A13，出版社 Article in Press，延续 V2 |
| 已核验可阅读投稿稿 | 3 | A09、A10、A12，均为已有 arXiv v1，本轮核证其身份与完整性 |
| 仅有可核对的元数据 | 10 | 未入库 PDF 或 XML，其中 8 篇待核对机构授权 |
| 已核验全文 XML | 0 | 单独计数 |
| 连身份元数据也未获取 | 0 | 37 条均可追溯 |

24 篇按原入库标准的已核验 PDF，加上 3 篇投稿稿，共 27 篇可供阅读。V3 实际新增出版版 PDF 为 D02、D03、D04、D05、D07、M01、M04、M05、M07、A05、A07、A11、C02。逐篇页数、哈希、来源和文件版本在入库清单。期刊公开网页正文、下载失败响应和页面外壳均未计入落盘全文。[逐篇获取清单](../manifests/literature_manifest.csv) · [37 条 V3 证据状态](../manifests/v3_evidence_status.csv)

## 实际 Edge 批次

用已获授权 Edge 会话，按题名查找 ScienceDirect 出版记录。DOI 组合检索未返回结果。通过出版方搜索结果勾选目标，使用 **Download articles** 生成 ZIP，五个 ZIP 的十四个 PDF 成员均通过本地 V2 ZIP/PDF 核验。D01 同 SHA 去重，其余 13 篇入库。保留了正式版本、期刊页数、身份与正文核验和文章 SHA-256。网络及系统代理配置沿用现状。[官方批量下载说明](https://www.elsevier.support/sciencedirect/answer/how-do-i-download-articles-and-chapters)

| 批次 | 验证结果 | ZIP SHA-256 |
| --- | --- | --- |
| B2.1 | D01 去重，M01 入库 | `3a4c6bf038d453f923a51c7550c787c874e4c3b2557ee44dc88ab9eedbb745e0` |
| B2.2 | A05、D03、A07 | `d6f9580bc24bf3dd3539c5f6850b992f40ad38eef8a7cb602eb60c60682b14a0` |
| B2.3 | D07、M04、M07 | `644b1e454c7956452f512d891e152e389b9f0a2086990bd53b10324f603a5295` |
| B2.4 | D04、A11、M05 | `dbd4e08a8c106eb7ebe6a979d1bdab8def0ff5aea6199881970130df6ad1681` |
| B2.5 | D02、C02、D05 | `75f053dbca475d22181934b3c51d41ee29ae8cdc55f6c22b14c398aee59782da` |

**B1 M01 作者稿**。25 页阅读器记录已有，最后保存链接得到的文件依旧是 HTML（7,243 B）。B2 得到 12 页出版版，已可阅读。作者稿单独文件仍未核验。C05 在 Springer 正式页面显示机构登录及订阅预览，本轮未取得 PDF。

## 数据与下一版协议

- D03 出版社 DOCX 已入库。Supplementary Table 3 核验了 29 次实测、25 种配方和三项成对响应。仍需澄清单道性、搭接和批次独立性。M05 三份 Origin 项目附件已核验归档结构，项目内部内容仍待解析。另取 D06、D08 全文可核对分组和冻结数据的重复风险。
- D01 有 27 个输入格点和三项成对响应。组角色保持未定，已生成输入专用清单，标签留在原始来源。D02、D04 已见配对实测数值，数据域和设备有差异，可作为来源独立性和协议锁定之前的备选。其标签暂未另行抽取或用于方法探索。
- M03 核实 7 个构件标识、8 个截面组合、878 个实测压痕。热场文件中的温度与时间为计算量，现有坐标证据不足以拼接到每个压痕。采用按构件保留的空间研究候选角色。
- 算法优先复查 A09/A10 的期刊版，再对 A12 和 A13 核对终版差异。A11 VOR 已得，可作为负迁移机制的直接对照。C03 与 C05 的竞争方法在准备和解释后续基准时有用，C01、C06 及 M06、M08 属第二批。A08 与 M02 暂缓，按预注册方法是否真正需要再评估。待获取的机构授权和公开候选逐 DOI 记录。
- 11 篇重点全文已各自完成精读。研究证据矩阵把作者方法、HEA_v8 可能简化和待验假设分别列出。研究角色、特征选择、模型及分组应在下一版协议正式锁定。

[重点精读索引](literature_evidence/README.md) · [D01 专项](d01_data_audit.md) · [D03 附件专项](d03_supplement_audit.md) · [M03 专项](m03_spatial_schema.md) · [算法证据矩阵](../manifests/algorithm_evidence_matrix.csv) · [候选数据登记](../manifests/dataset_registry_candidate.csv) · [补充材料清单](../manifests/supplementary_manifest.csv)

## 工程核验与边界

V3 单元测试 20/20。OpenAlex、Elsevier、Unpaywall 的授权测试独立保留了具体配置阻塞。正式全文与 V3 审核 ZIP 保存本地，公开提交只含代码、文献元数据、SHA-256 和原创证据记录。Phase I 冻结状态、模型与实验均未动用。[API 实测与阻塞](v3_api_validation.md) · [获取尝试日志](../manifests/source_attempts.csv)
