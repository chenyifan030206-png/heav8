# HEA_v8 Phase I-B 获取报告

<!-- v2-summary-start -->
## V2 当前结果

清单共 37 篇，已核验 PDF 24 篇，其中接受稿 0 篇。仅有投稿稿 3 篇，未获取 PDF 10 篇，已核验全文 XML 0 篇。
本轮自动新增已核验 PDF 1 篇（M03）。普通 Edge 授权落盘累计 14 篇。机构访问待核 10 篇。

[逐篇来源尝试](../manifests/source_attempts.csv) · [缓存可用性](../manifests/openalex_content_availability.csv) · [API 与浏览器能力实测](api_capability_report.md) · [验收](automation_validation.md) · [M03 数据审计](m03_dataset_audit.md)
<!-- v2-summary-end -->

## V1 历史记录（审核基准）

本轮对 37 个不重复 DOI 建立核验清单。10 篇新获取且通过全文核验，0 篇有已验证的旧藏副本，3 篇有候选 PDF 待正式版核验，24 篇未获取。缺失 DOI 文件只含未获取行。16 篇列入机构访问待核队列，与未验证或未获取状态重叠。机构访问标志由公开版本线索及当前文件状态生成，实际订购范围以出版社页面为准。

| 编号 | 结果 | 核验线索 |
| --- | --- | --- |
| D01 | ACQUIRED_VERIFIED | DOI and title at the head, readable multi-page body, end matter |
| D02 | MISSING | No verified complete PDF captured through current public routes |
| D03 | MISSING | No verified complete PDF captured through current public routes |
| D04 | MISSING | No verified complete PDF captured through current public routes |
| D05 | MISSING | No verified complete PDF captured through current public routes |
| D06 | MISSING | No verified complete PDF captured through current public routes |
| D07 | MISSING | No verified complete PDF captured through current public routes |
| D08 | MISSING | No verified complete PDF captured through current public routes |
| D09 | ACQUIRED_VERIFIED | DOI and title at the head, readable multi-page body, end matter |
| D10 | ACQUIRED_VERIFIED | DOI and title at the head, readable multi-page body, end matter |
| M01 | MISSING | No verified complete PDF captured through current public routes |
| M02 | MISSING | No verified complete PDF captured through current public routes |
| M03 | MISSING | No verified complete PDF captured through current public routes |
| M04 | MISSING | No verified complete PDF captured through current public routes |
| M05 | MISSING | No verified complete PDF captured through current public routes |
| M06 | MISSING | No verified complete PDF captured through current public routes |
| M07 | MISSING | No verified complete PDF captured through current public routes |
| M08 | MISSING | No verified complete PDF captured through current public routes |
| A01 | ACQUIRED_VERIFIED | DOI and title at the head, readable multi-page body, end matter |
| A02 | ACQUIRED_VERIFIED | DOI and title at the head, readable multi-page body, end matter |
| A03 | ACQUIRED_VERIFIED | DOI and title at the head, readable multi-page body, end matter |
| A04 | ACQUIRED_VERIFIED | DOI and title at the head, readable multi-page body, end matter |
| A05 | MISSING | No verified complete PDF captured through current public routes |
| A06 | ACQUIRED_VERIFIED | DOI and title at the head, readable multi-page body, end matter |
| A07 | MISSING | No verified complete PDF captured through current public routes |
| A08 | MISSING | No verified complete PDF captured through current public routes |
| A09 | UNVERIFIED | Only submitted manuscript captured; accepted / published file unverified |
| A10 | UNVERIFIED | Only submitted manuscript captured; accepted / published file unverified |
| A11 | MISSING | No verified complete PDF captured through current public routes |
| A12 | UNVERIFIED | Only submitted manuscript captured; accepted / published file unverified |
| A13 | ACQUIRED_VERIFIED | DOI and title at the head, readable multi-page body, end matter |
| C01 | MISSING | No verified complete PDF captured through current public routes |
| C02 | MISSING | No verified complete PDF captured through current public routes |
| C03 | MISSING | No verified complete PDF captured through current public routes |
| C04 | ACQUIRED_VERIFIED | DOI and title at the head, readable multi-page body, end matter |
| C05 | MISSING | No verified complete PDF captured through current public routes |
| C06 | MISSING | No verified complete PDF captured through current public routes |

## 本地查重与版本检查

- 对本机 HEA_v7 与 HEA_v8 搜索区域扫描了 385 份 PDF/CAJ，使用可提取的首部正文 DOI 和标题比对。图像扫描件与 CAJ 的文本可读性有限。D01 是本轮手动授权下载，之后由本地流程正式导入。
- PDF 核查使用 DOI、题名、可读正文、结束部分、版本、页数及 SHA-256。A13 是出版社 Article in Press，按其实际版本登记。A09、A10、A12 仅保留候选投稿稿的私人副本。三篇仍需核验正式发表版或接受稿。
- 外部存档和作者代码见补充清单。HTTP 200 表示链接当前可访问，代码、数据内容及再分发权需逐一复核。HTML、摘要、错误页与补充材料均未计为论文全文。

## 下载尝试与恢复

- 本机未发现可运行的已有 InstSci 安装。建立工作树私有配置，源自官方仓库提交 `7a233a4df767c7fe64f03491ef1b6abe84d08c34`，实际包版本 0.2.0，CloakBrowser 0.7.3。上游 README 显示 0.1.0 版本徽章。
- 已读 SKILL.md、README.md、AGENTS.md 及 publisher PDF workflow。实际运行 DOI 文本输入队列及开放获取，导入入口支持 TXT/CSV/TSV。浏览器任务按出版商分组；失败后保留任务状态和日志。可通过 `instsci jobs status`、`jobs tail` 与 `jobs resume --transient-only` 处理暂态失败。CloakBrowser 激活缺失属于环境阻塞，观察到在进入机构登录前中止。
- Unpaywall 本轮无用户邮箱配置，返回 HTTP 422。继续查 OpenAIRE、Crossref、OpenAlex、出版社开放页面及机构存档，并按预览、重定向错误、全文或投稿稿登记。D07、A11 等开放来源出现传输或页面限制，开放许可索引记录不等同于落盘成功。
- 另用常规 Edge 的授权网络路径。D01 在用户关闭 VPN 后由用户保存至原项目的 references 目录。本地程序验证 DOI、身份、页数和 SHA-256 后复制入文献库，源文件保留。浏览器 UI 获取状态两次超时，未完成浏览器端自动点击。ScienceDirect 官方批量入口只显示给具有相应订阅的组织账户。联网部分使用官方功能，新增 PDF 或官方 ZIP 落盘后由本地程序批量验收、归档及去重。实测以已验证的 D01 和伪装成 PDF 的 HTML 错误页组成的本地 ZIP，成功识别已导入的 D01 并拒绝错误页。出版社端批量下载的订阅资格尚未实测。
- 本地处理不读取浏览器凭据。公开分支只记录元数据、哈希和审计结果。

[InstSci 官方仓库](https://github.com/Rimagination/instsci) · [ScienceDirect 官方批量下载说明](https://www.elsevier.support/sciencedirect/answer/how-do-i-download-articles-and-chapters) · [Elsevier 网站条款](https://www.elsevier.com/legal/elsevier-website-terms-and-conditions)

补充线索按状态计数。ARTICLE_STATEMENT 4，HTTP_403 1，LOCAL_ASSET_RETRIEVED 1，ProxyError 1，REACHABLE_HTTP_200 7，UNCONFIRMED 27。

机构访问待核编号。D02、D03、D04、D05、D06、D08、M02、M05、M06、M08、A07、A08、A09、A10、A12、C03。
