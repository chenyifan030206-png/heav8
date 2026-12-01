# V3 API 和授权核验

## OpenAlex

| 检查项 | 本轮证据 |
| --- | --- |
| 参数配置 | 本地启动入口的只读检查显示 OPENALEX_API_KEY、UNPAYWALL_EMAIL、ELSEVIER_API_KEY、ELSEVIER_INST_TOKEN 均未配置。 |
| 预算 | 2026-12-02 实际访问官方 `/rate-limit`，未带凭据时返回 HTTP 401。官方文档列出 `rate_limit.daily_used_usd` 与 `rate_limit.daily_remaining_usd`，与代码解析一致。带授权的返回结构、实时余额与费用待核。代码仅在两个字段齐备且可确认本日免费额度时发出内容请求。 |
| 内容 | A05 为独立 PDF 试点，浏览器已取得发表版，缓存渠道的 HTTP、二进制和版本仍待核。试点无法核验 PDF 时按缓存标志尝试 TEI。以试点独立验证成功为后续五篇的门槛。 |
| A09、A10、A12 | 本机三份投稿稿逐篇对照 arXiv v1、题名、作者、水印和正文，页数 38、14、13。A10 仓储直接链接对应期刊 DOI。A09 与 A12 本地题头题名及作者与期刊元数据一致。期刊终版比对待获取。 |
| 版本比较 | 自动测试覆盖哈希不同但正规化正文相同、近似正文、出版标记冲突等情形。未取得三篇的真实 OpenAlex 缓存副本，实际比较均待执行。 |

[官方身份与额度](https://help.openalex.org/api/authentication/) · [全文与 TEI 说明](https://help.openalex.org/access/fulltext/) · [A09 arXiv](https://arxiv.org/abs/2409.03149v1) · [A10 arXiv](https://arxiv.org/abs/2004.02382v1) · [A12 arXiv](https://arxiv.org/abs/2407.16935v1)

## Elsevier

| 对照 | 浏览器出版 PDF 实物 | Article Retrieval API |
| --- | --- | --- |
| D01 | 15 页。批量包内的副本逐 DOI 去重 | 缺 API Key，认证、PDF 和 FULL XML 均待授权实测 |
| D07 | 18 页，出版社开放获取 | 缺 API Key，认证、PDF 和 FULL XML 均待授权实测 |
| D03 | 4 页，机构浏览器实际获得 | 缺 API Key，认证、PDF 和 FULL XML 均待授权实测 |

- V2 将部分单件拒绝应用到后续请求，本轮将单件权限、格式和暂时失败限定到相应 DOI 或格式。账户认证失败、服务正文明确指出 API Key 无此 API 权限、以及 429 才会提前结束相应轮次。一次文章拒绝之后，其他 DOI 仍逐项检查。HTML 和仅含摘要的 XML 不计入全文。
- 授权浏览器的 PDF 只能证明浏览器渠道。Elsevier 官方接口的文章和格式权限各自需要实测。Unpaywall 邮箱缺失仅影响其本身。
- 本地入口为 `phase1b_literature/start_v3_retrieval.ps1`，`-StatusOnly` 只显示布尔值。交互输入在当前任务的 PowerShell 进程及其子进程使用，退出时恢复原环境。无需在聊天、GitHub 或命令参数传递凭据。

[Elsevier API 授权范围](https://dev.elsevier.com/tecdoc_article_access.html) · [逐渠道尝试](../manifests/source_attempts.csv)
