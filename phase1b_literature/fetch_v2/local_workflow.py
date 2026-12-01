"""Connect the V2 workflow to the existing local runtime and report files."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import datetime, timezone
import importlib
import json
import os
from pathlib import Path
import re
import sys

from .intake import read_csv, write_csv
from .sources import D01, M03, PRIORITY
from .transport import digest, public_url
from .workflow import ATTEMPT_FIELDS, OA_FIELDS, Workflow

RESOLVED = {"ACQUIRED_VERIFIED", "EXISTING_VERIFIED"}


@contextmanager
def exclusive(path):
    """An OS-backed lock is released if this process is interrupted."""
    import msvcrt
    import errno
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a+b") as lock:
        lock.seek(0)
        if not lock.read(1):
            lock.write(b"\0")
            lock.flush()
        lock.seek(0)
        try:
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError as error:
            if error.errno in (errno.EACCES, errno.EAGAIN, errno.EDEADLK):
                raise SystemExit("Another literature_fetch process is active.") from None
            raise
        try:
            yield
        finally:
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)


def historical_attempts(catalog, papers):
    for index, paper in enumerate(papers, 1):
        path = catalog.private / "discovery" / f"{index:02}" / "attempts.json"
        if not path.is_file():
            continue
        for attempt in json.loads(path.read_text(encoding="utf-8")):
            row = dict.fromkeys(ATTEMPT_FIELDS, "")
            row.update(
                doi=paper["doi"], channel="PHASE1B_V1_PUBLIC_HTTP", operation=attempt.get("kind", ""),
                status="STAGED_HISTORICAL" if attempt.get("file") else "HISTORICAL_ATTEMPT",
                http_status=attempt.get("http", ""), source_host=public_url(attempt.get("url") or ""),
                file_type="pdf" if attempt.get("kind") == "pdf" else "",
                version=attempt.get("version") or "", detail=attempt.get("error", ""),
            )
            yield row


def public_attempts(flow):
    if not flow.attempts.is_file():
        return []
    rows = []
    for line in flow.attempts.read_text(encoding="utf-8").splitlines():
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            # Preserve the journal, including a partial last record after interruption.
            continue
    return rows


def ris_report(papers, path):
    def one_line(value):
        return re.sub(r"\s+", " ", value).strip()
    sections = []
    for paper in papers:
        lines = ["TY  - JOUR", "TI  - " + one_line(paper["title"])]
        lines.extend("AU  - " + one_line(name) for name in paper["authors"].split(" / ") if name)
        lines.extend(["JO  - " + one_line(paper["journal"]), "PY  - " + str(paper["publication_year"]),
                      "DO  - " + paper["doi"], "UR  - https://doi.org/" + paper["doi"], "ER  -"])
        sections.append("\n".join(lines))
    path.write_text("\n\n".join(sections) + "\n", encoding="utf-8")


def update_supplements(flow):
    if not flow.supp:
        return
    path = flow.root / "manifests/supplementary_manifest.csv"
    rows = read_csv(path)
    additions = set(item["source"] for item in flow.supp.values())
    rows = [item for item in rows if item["source"] not in additions
            and not (item["id"] == "M03" and item["kind"] == "availability_note")]
    rows.extend(flow.supp.values())
    write_csv(path, rows, tuple(rows[0]))


def update_download_report(root, manifest):
    path = root / "reports/download_report.md"
    text = path.read_text(encoding="utf-8")
    opening, closing = "<!-- v2-summary-start -->", "<!-- v2-summary-end -->"
    counts = Counter(p["task_state"] for p in manifest)
    verified = [p for p in manifest if p["status"] in RESOLVED]
    new_auto = [p["id"] for p in verified if p["acquisition_channel"] not in {
        "EDGE_BROWSER", "PHASE1B_V1_PUBLIC", "ZOTERO", "INSTSCI_BROWSER", "LOCAL_INBOX", ""
    }]
    browser_count = sum(p["acquisition_channel"] == "EDGE_BROWSER" for p in verified)
    xml_count = sum(bool(p["xml_status"]) for p in manifest)
    missing_count = sum(p["status"] == "MISSING" for p in manifest)
    manual_count = sum(p["manual_auth_pending"] == "YES" for p in manifest)
    summary = "\n".join([
        opening, "## V2 当前结果", "",
        f"清单共 {len(manifest)} 篇，已核验 PDF {len(verified)} 篇，其中接受稿 "
        f"{counts['ACCEPTED_MANUSCRIPT_VERIFIED']} 篇。仅有投稿稿 {counts['PREPRINT_ONLY']} 篇，"
        f"未获取 PDF {missing_count} 篇，已核验全文 XML {xml_count} 篇。",
        f"本轮自动新增已核验 PDF {len(new_auto)} 篇（{'、'.join(new_auto) or '无'}）。"
        f"普通 Edge 授权落盘累计 {browser_count} 篇。机构访问待核 {manual_count} 篇。",
        "",
        "[逐篇来源尝试](../manifests/source_attempts.csv) · [缓存可用性](../manifests/openalex_content_availability.csv)"
        " · [API 与浏览器能力实测](api_capability_report.md) · [验收](automation_validation.md) · [M03 数据审计](m03_dataset_audit.md)",
        closing, "",
    ])
    if opening in text:
        start = text.index(opening)
        end = text.index(closing, start) + len(closing)
        text = text[:start] + summary.rstrip() + text[end:]
    else:
        title, baseline = text.split("\n", 1)
        text = title + "\n\n" + summary + "\n## V1 历史记录（审核基准）\n" + baseline
    path.write_text(text, encoding="utf-8")


def update_outputs(flow, oa, historical):
    manifest = []
    attempts = public_attempts(flow)
    xml_hashes = {digest(file) for file in flow.private.glob("*.xml")}
    for index, doi in enumerate(flow.catalog.doi_list, 1):
        paper = flow.catalog.row(index)[0]
        related = [event for event in attempts if event["doi"] == doi]
        pdf = [event for event in related if event["sha256"] == paper["pdf_sha256"] and
               event["status"] in {"PDF_VERIFIED", "ACCEPTED_MANUSCRIPT_VERIFIED", "PREPRINT_ONLY",
                                   "IMPORTED", "ALREADY_VERIFIED", "ALREADY_IMPORTED"}]
        xml = [event for event in related if event["status"] == "FULLTEXT_XML_VERIFIED"
               and event["sha256"] in xml_hashes]
        fallback_channel = "EDGE_BROWSER" if doi == D01 else (
            "PHASE1B_V1_PUBLIC" if paper["pdf_local_filename"] else ""
        )
        source = pdf[-1]["channel"] if pdf else fallback_channel
        if doi == D01 and paper["status"] in RESOLVED:
            source = "EDGE_BROWSER"
        state = {"ACQUIRED_VERIFIED": "PDF_VERIFIED", "EXISTING_VERIFIED": "PDF_VERIFIED",
                 "UNVERIFIED": "PREPRINT_ONLY" if paper["pdf_version"] == "submittedVersion"
                 else "VERSION_UNVERIFIED"}.get(paper["status"], "")
        if paper["pdf_version"] == "acceptedVersion" and state == "PDF_VERIFIED":
            state = "ACCEPTED_MANUSCRIPT_VERIFIED"
        paper.update(
            acquisition_channel=source, file_type="pdf" if paper["pdf_local_filename"] else "",
            task_state=state or ("FULLTEXT_XML_VERIFIED" if xml else "USER_ACTION_REQUIRED"),
            xml_status="FULLTEXT_XML_VERIFIED" if xml else "",
            xml_sha256=xml[-1]["sha256"] if xml else "",
            xml_channel=xml[-1]["channel"] if xml else "",
        )
        manifest.append(paper)
    write_csv(flow.manifest, manifest, tuple(manifest[0]))
    update_download_report(flow.root, manifest)
    if oa:
        write_csv(flow.root / "manifests/openalex_content_availability.csv", oa, OA_FIELDS)
    write_csv(flow.root / "manifests/source_attempts.csv", list(historical) + attempts, ATTEMPT_FIELDS)
    missing = [paper["doi"] for paper in manifest if paper["status"] == "MISSING"]
    (flow.root / "missing_dois.txt").write_text("\n".join(missing) + "\n", encoding="utf-8")
    pending = [paper for paper in manifest if paper["status"] not in RESOLVED]
    ris_report(pending, flow.root / "pending_fulltext.ris")
    flow.browser.review_queue()
    oa_path = flow.root / "manifests/openalex_content_availability.csv"
    if oa_path.is_file():
        by_doi = {row["doi"]: row for row in read_csv(oa_path)}
        ids = [p["doi"] for p in pending if by_doi.get(p["doi"], {}).get("has_content_pdf") == "True"]
        (flow.root / "oa_eligible_dois.txt").write_text("\n".join(ids) + ("\n" if ids else ""), encoding="utf-8")
    print("PDF status:", dict(Counter(p["status"] for p in manifest)), "XML:", sum(bool(p["xml_status"]) for p in manifest))
    return manifest


def run(args, root):
    runtime = root / "_local"
    if not (runtime / "assemble.py").is_file() or not (runtime / "browser_intake.py").is_file():
        raise SystemExit("The Phase I-B local catalog and intake modules are required in _local.")
    requested = args.input.resolve() if args.input else None
    inboxes = [path.resolve() for path in args.inbox]
    os.chdir(root.parent)
    sys.path.insert(0, str(runtime))
    catalog = importlib.import_module("assemble")
    browser = importlib.import_module("browser_intake")
    with exclusive(runtime / "fetch_v2/workspace.lock"):
        flow = Workflow(catalog, browser)
        history = list(historical_attempts(catalog, flow.rows))
        if inboxes:
            flow.check_inbox(inboxes, args.inbox_channel)
        local = [catalog.row(index)[0] for index in range(1, len(catalog.doi_list) + 1)]
        pending = [paper for paper in local if paper["status"] not in RESOLVED]
        selected = {line.strip().lower().removeprefix("https://doi.org/") for line in
                    requested.read_text(encoding="utf-8-sig").splitlines() if line.strip()} if requested else None
        if selected is not None:
            unknown = selected.difference(doi.lower() for doi in catalog.doi_list)
            if unknown:
                raise SystemExit(f"Input has {len(unknown)} DOI(s) outside the locked 37-item catalog.")
            pending = [paper for paper in pending if paper["doi"].lower() in selected]
        def priority(paper):
            return (PRIORITY.index(paper["id"]) if paper["id"] in PRIORITY else len(PRIORITY), paper["id"])
        pending.sort(key=priority)
        oa = []
        if args.mode != "intake":
            # M03 first provides a live positive cache probe without consuming any content credits.
            with ThreadPoolExecutor(max_workers=4) as pool:
                results = list(pool.map(lambda p: flow.get_metadata(p, args.refresh_metadata), local))
            metadata = {paper["doi"]: result for paper, (result, _) in zip(local, results, strict=True)}
            oa = [flow.content_row(paper, result, status, True, args.refresh_metadata and paper["doi"] == M03)
                  for paper, (result, status) in zip(local, results, strict=True)]
            write_csv(flow.root / "manifests/openalex_content_availability.csv", oa, OA_FIELDS)
            if args.mode == "openalex":
                pilot = next(paper for paper in local if paper["id"] == "A05")
                flow.cache_content([pilot, *[paper for paper in pending if paper["id"] != "A05"]],
                                   metadata, args.openalex_content_limit, require_pilot=True)
            if args.mode == "auto":
                with ThreadPoolExecutor(max_workers=4) as pool:
                    available = list(pool.map(lambda p: flow.repositories(p, metadata[p["doi"]]), pending))
                still_pending = [paper for paper, found in zip(pending, available, strict=True) if not found]
                flow.cache_content(still_pending, metadata, args.openalex_content_limit, require_pilot=True)
                flow.elsevier(still_pending)
                if selected is None or M03 in selected:
                    flow.zenodo()
                    update_supplements(flow)
        update_outputs(flow, oa, history)
