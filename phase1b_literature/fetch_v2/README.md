# Phase I-B 文献获取 V2

入口 `phase1b_literature/literature_fetch.py` 在既有 Phase I-B 工作树运行。它复用本机 `_local/assemble.py`、`_local/browser_intake.py` 和现有 DOI/首轮核验资料。该工作树的本地运行包与结果目录由 Git 忽略。实测 Python 3.12、PyMuPDF 2.2、requests 2.34.2、BeautifulSoup 4.15.0。

```powershell
$py = '.\phase1b_literature\_local\venv\Scripts\python.exe'
& $py .\phase1b_literature\literature_fetch.py --mode auto
& $py .\phase1b_literature\literature_fetch.py --mode metadata --refresh-metadata
& $py .\phase1b_literature\literature_fetch.py --mode intake --inbox ..\heav8\references --inbox-channel EDGE_BROWSER
& $py -m unittest -v phase1b_literature.fetch_v2.test_fetch
```

`auto` 依默认状态选择全部待补条目，包括仅有投稿稿的 DOI。`--input` 将联网获取限制到一个 UTF-8 DOI 清单。若选择 `missing_dois.txt`，该文件按既有定义仅含没有 PDF 的 DOI。可用 `--inbox` 先并入本地 PDF、ZIP 或 XML，再继续查找。可按来源选 `EDGE_BROWSER`、`ZOTERO` 或 `INSTSCI_BROWSER`。XML 具有独立核验状态。

联网归档结果以 DOI、版本和 SHA-256 存档。期刊正文的身份核验使用 DOI 和题名，全文检查需要可读正文和结束部分。许可证来自已识别的来源，未知许可保留未核实状态。文件只落在忽略目录。将原下载和失败日志留在本机，公开来源尝试表使用主机名，省略签名 URL、查询参数和凭据。

已验证的 PDF 从下一轮目标剔除，已缓存下载从本地重新验收。HTTP 字节续传仅在强 ETag、已知长度、Content-Range 和当前部分文件匹配时执行。其他部分文件从头取。项目级锁防止两个 V2 CLI 同时写入；浏览器监听器通过 V2 入口交接。

所有凭据由本机环境传入。缺失的渠道独立暂停，其余来源继续。OpenAlex Content API 以官方免费预算和本项目持久化的 UTC 日上限为约束。官方 CLI 0.3.3 已另行检查参数。 [一次性授权与人工步骤](../user_action_required.txt) · [真实能力验证](../reports/api_capability_report.md)

V3 可从 `phase1b_literature/start_v3_retrieval.ps1` 一次输入本次任务凭据。以 `-StatusOnly` 查看配置状态。独立的 `--mode openalex --input .\phase1b_literature\oa_eligible_dois.txt` 始终先核验 A05 缓存试点，即使其他渠道已取得 A05。随后启动器独立运行开放仓储与 Elsevier 流程。 [V3 授权实测](../reports/v3_api_validation.md)
