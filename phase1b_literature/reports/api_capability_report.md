# V2 获取渠道实测

| 渠道 | 实际证据与边界 |
| --- | --- |
| Unpaywall | V1 无有效邮箱时产生 HTTP 422。V2 的入口独立检查 `UNPAYWALL_EMAIL`，为空则记录跳过，当前未向服务发送请求。测试覆盖 best_oa_location 和全部 oa_locations 的有效 PDF 去重及版本排序。 |
| OpenAlex 元数据 | 实际检查全部 37 个 DOI。36 篇返回 DOI 一致的 Work 记录，D10 不在当前结果中（404）。记录 Work ID、开放状态、最佳和全部来源摘要、PDF 与 Grobid XML 标志、官方缓存 URL、版本和许可。 |
| OpenAlex Content API | 对 M03 的官方缓存 PDF 发出无密钥 HEAD，返回 HTTP 401。官方索引报告 PDF 与 XML 可用。缺少 `OPENALEX_API_KEY`，未执行带密钥的全文获取。配置后先检查官方免费配额，并限制在本项目的 UTC 日上限内。 |
| OpenAlex 官方 CLI | 在独立本地环境安装 0.3.3，实际运行 `openalex download --help`。支持 `--output`、`--ids`、`--content pdf`、`--workers 2` 和默认 `--resume`。真实全文主流程走官方 Content API。 |
| Elsevier 官方 API | 本机无 `ELSEVIER_API_KEY` 或机构令牌。D01 无密钥诊断响应 HTTP 429，未重试。D01、D03 的 API 认证、内容权限及 PDF/XML 全文均待真实授权核验。适配器按 DOI 请求 `META_ABS` 及 `FULL`，分别验证身份、PDF 与 XML。仅在 D01、D03 的全文及身份验证通过后扩批。401 终止授权渠道，403 停止相应格式或权限，429 读 Retry-After，暂态错误最多三次重试。 |
| Edge 原有会话 | 浏览器运行正常，本次确实读取到 D01 的 15 页 PDF 阅读器。M01 的 DOI 跳转、全文访问标识、大学机构识别、View PDF 和 View Open Manuscript 均可见。公开作者稿确实打开 25 页，页首另指向正式版。保存窗口给出 `init.htm`，本轮未取得可验证作者稿文件。HTTP 作者稿入口返回 403。 |
| Edge 官方批量下载 | 目标 DOI 检索在 Edge 网页标题中加载，批量下载控件和传输未确认。仅目标 DOI 的确认队列在本机。官方组织批量下载由用户确认，后续复用本地监听入库。 |
| InstSci 可见流程 | 保留既有 0.2.0，源码提交 `7a233a4df767c7fe64f03491ef1b6abe84d08c34`；复读 SKILL 与 publisher PDF workflow。V1 所用 CloakBrowser 0.7.3 曾在机构登录前因缺少激活而中止。V2 未运行新的 CloakBrowser 采集。 |
| Zotero | Edge 的 Zotero Connector 5.0.218 已找到。Windows 程序注册、常用路径及 Zotero 资料目录未发现桌面端。未建立集合，也未实测 Find Available PDF。按基准导出 27 个待复核 DOI 的 RIS，同时保留当前待补版本。 |

[OpenAlex 全文 API](https://help.openalex.org/access/fulltext/) · [OpenAlex CLI](https://help.openalex.org/access/cli/) · [OpenAlex 配额](https://help.openalex.org/api/authentication/) · [Unpaywall API](https://unpaywall.org/products/api)

[Elsevier Full Text Retrieval API](https://dev.elsevier.com/documentation/FullTextRetrievalAPI.wadl) · [认证](https://dev.elsevier.com/tecdoc_api_authentication.html) · [访问权限](https://dev.elsevier.com/tecdoc_article_access.html) · [文本与数据挖掘](https://www.elsevier.com/about/policies-and-standards/text-and-data-mining)

[浏览器官方批量下载](https://www.elsevier.support/sciencedirect/answer/how-do-i-download-articles-and-chapters) · [M01 出版社页面](https://www.sciencedirect.com/science/article/pii/S2214860418308443) · [Zotero 附件功能](https://www.zotero.org/support/attaching_files) · [InstSci 固定源码](https://github.com/Rimagination/instsci/tree/7a233a4df767c7fe64f03491ef1b6abe84d08c34)
