"""Restartable acquisition workflow for the Phase I-B DOI catalog."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock
from shutil import copy2
import time

from bs4 import BeautifulSoup

from .intake import archive_pdf, import_zip, manuscript_relation, read_csv, xml_evidence
from .sources import (
    CURATED, D01, D03, D07, ELSEVIER, M01, M01_MANUSCRIPT_LINK, M03, M03_FILES,
    OPEN_MANUSCRIPT, ZENODO, Candidate, Elsevier, candidates,
    openalex_metadata, openalex_url, unpaywall,
)
from .transport import RetrievalError, Transport, atomic_json, digest, public_url


VALID_PDF = {"PDF_VERIFIED", "ACCEPTED_MANUSCRIPT_VERIFIED"}
ELSEVIER_STOP = {"ACCOUNT_AUTH_REQUIRED", "ACCOUNT_API_ENTITLEMENT_DENIED"}
ELSEVIER_ARTICLE_STATES = {"ARTICLE_ENTITLEMENT_DENIED", "ARTICLE_FORMAT_UNAVAILABLE"}
ARTIFACT_LIMIT = {"xml": 24_000_000, "metadata": 2_000_000}
ATTEMPT_FIELDS = (
    "time_utc", "doi", "channel", "operation", "status", "http_status",
    "source_host", "file_type", "version", "license", "sha256", "detail",
)
OA_FIELDS = (
    "id", "doi", "v1_pending", "work_id", "metadata_status", "is_oa", "oa_status",
    "best_oa_location", "locations", "has_content_pdf", "has_content_grobid_xml",
    "content_urls", "versions", "licenses", "pdf_head_http", "content_api_status",
)


def has_pdf_header(path):
    with path.open("rb") as stream:
        return stream.read(5) == b"%PDF-"


class Workflow:
    def __init__(self, catalog, browser, journal=None):
        self.catalog = catalog
        self.browser = browser
        self.root = catalog.root
        self.private = catalog.private / "fetch_v2"
        self.private.mkdir(parents=True, exist_ok=True)
        self.manifest = self.root / "manifests/literature_manifest.csv"
        self.attempts = journal or self.private / "attempts.jsonl"
        self.lock = Lock()
        self.openalex_key = os.getenv("OPENALEX_API_KEY", "").strip()
        self.elsevier_key = os.getenv("ELSEVIER_API_KEY", "").strip()
        self.elsevier_token = os.getenv("ELSEVIER_INST_TOKEN", "").strip()
        self.email = os.getenv("UNPAYWALL_EMAIL", "").strip()
        self.rows = read_csv(self.manifest)
        baseline_ris = self.root / "v2_initial_pending.ris"
        self.v1_pending = {line.split("  - ", 1)[1] for line in baseline_ris.read_text(encoding="utf-8-sig").splitlines()
                           if line.startswith("DO  - ")} if baseline_ris.is_file() else set()
        self.supp = {}

    def record(self, doi, channel, operation, status, *, http=None, url="", file_type="",
               version="", license_id="", sha="", detail=""):
        row = dict(zip(ATTEMPT_FIELDS, (
            datetime.now(timezone.utc).isoformat(timespec="seconds"), doi, channel, operation,
            status, http or "", public_url(url), file_type, version, license_id, sha, detail,
        ), strict=True))
        encoded = (json.dumps(row, ensure_ascii=False) + "\n").encode("utf-8")
        with self.lock, self.attempts.open("a+b") as stream:
            if stream.tell():
                stream.seek(-1, 2)
                if stream.read(1) != b"\n":
                    stream.write(b"\n")
            stream.write(encoded)
            stream.flush()
        return row

    def transport(self, doi, route, operation, url):
        def on_event(status, http, detail):
            self.record(doi, route, operation, status, http=http, detail=detail, url=url)
        return Transport(on_event)

    def fail(self, doi, route, operation, url, error, kind=""):
        if route == "ELSEVIER_API" and error.status == 429:
            self.elsevier_rate_limited = True
        if route == "ELSEVIER_API" and error.reason in ELSEVIER_STOP | ELSEVIER_ARTICLE_STATES:
            state = error.reason
        elif error.status == 401:
            state = "API_AUTH_REQUIRED" if route.endswith("API") else "USER_ACTION_REQUIRED"
        elif error.status == 403:
            state = "API_ENTITLEMENT_DENIED" if route.endswith("API") else "USER_ACTION_REQUIRED"
        elif error.status in (429, 500, 502, 503, 504) or error.reason.endswith(("Timeout", "Error")):
            state = "TEMPORARY_FAILURE"
        elif error.status is None and error.reason.startswith(("PDF_", "XML_", "INVALID_", "UNEXPECTED_")):
            state = "REJECTED"
        else:
            state = "NOT_AVAILABLE"
        self.record(doi, route, operation, state, http=error.status, url=url,
                    file_type=kind, detail=error.reason + (f"; retry after {error.retry_after}s" if error.retry_after is not None else ""))
        return state

    def get_metadata(self, paper, probe):
        doi = paper["doi"]
        route = "OPENALEX_METADATA"
        url = "https://api.openalex.org"
        path = self.private / (paper["id"] + ".openalex.json")
        result = {}
        status = "AVAILABLE_METADATA"
        try:
            if not probe and path.is_file():
                result = json.loads(path.read_text(encoding="utf-8"))
            else:
                transport = self.transport(doi, route, "work", url)
                result = openalex_metadata(transport, doi, self.openalex_key)
                atomic_json(path, result)
            self.record(doi, route, "work", "OA_AVAILABLE" if (result.get("has_content") or {}).get("pdf") else status,
                        url=url, detail="Work identity and cache fields")
        except RetrievalError as error:
            status = self.fail(doi, route, "work", url, error)
            if path.is_file():
                result = json.loads(path.read_text(encoding="utf-8"))
                status += "_CACHED_METADATA"
        return result, status

    def content_row(self, paper, record, status, selected, probe):
        doi = paper["doi"]
        content = record.get("has_content") or {}
        opened = record.get("open_access") or {}
        pdf = openalex_url(record, "pdf")
        xml = openalex_url(record, "grobid-xml")
        head_status = ""
        api_status = ("READY_WITH_CONFIGURED_KEY" if self.openalex_key else "KEY_REQUIRED"
                      ) if (pdf or xml) else "NO_ADVERTISED_CONTENT"
        if pdf and selected and probe:
            transport = self.transport(doi, "OPENALEX_CONTENT_API", "pdf_head", pdf)
            try:
                head_status = transport.metadata(pdf, method="HEAD", attempts=1)
                self.record(doi, "OPENALEX_CONTENT_API", "pdf_head", "REACHABLE_METADATA_ONLY",
                            http=head_status, url=pdf, file_type="pdf")
            except RetrievalError as error:
                head_status = error.status or ""
                self.fail(doi, "OPENALEX_CONTENT_API", "pdf_head", pdf, error, "pdf")
        def compact(item):
            if not item:
                return {}
            venue = item.get("source") or {}
            return {
                "landing_host": public_url(item.get("landing_page_url") or ""),
                "pdf_host": public_url(item.get("pdf_url") or ""),
                "is_oa": item.get("is_oa"), "version": item.get("version"),
                "license": item.get("license"), "source": venue.get("display_name"),
            }
        locations = [compact(item) for item in (record.get("locations") or []) if item]
        return dict(zip(OA_FIELDS, (
            paper["id"], doi, doi in self.v1_pending, (record.get("id") or "").rsplit("/", 1)[-1], status,
            opened.get("is_oa", ""), opened.get("oa_status", ""),
            json.dumps(compact(record.get("best_oa_location")), ensure_ascii=False),
            json.dumps(locations, ensure_ascii=False), content.get("pdf", ""), content.get("grobid_xml", ""),
            json.dumps({key: value for key, value in (("pdf", pdf), ("grobid_xml", xml)) if value}),
            "|".join(sorted({x["version"] for x in locations if x["version"]})),
            "|".join(sorted({x["license"] for x in locations if x["license"]})),
            head_status, api_status,
        ), strict=True))

    def fetch(self, paper, candidate, kind="pdf", *, api=None, params=None, archive=True, attempts=4):
        doi = paper["doi"]
        url, channel = candidate.url, candidate.route
        key = hashlib.sha256(f"{doi}|{channel}|{kind}|{url}".encode()).hexdigest()
        target = self.private / (key + (".xml" if kind == "metadata" else "." + kind))
        transport = self.transport(doi, channel, kind, url)
        try:
            if not target.is_file():
                if api:
                    http = api.request(transport, doi, kind, target)
                else:
                    http = transport.download(url, target, params=params,
                                              max_bytes=ARTIFACT_LIMIT.get(kind, 100_000_000), attempts=attempts)
                self.record(doi, channel, kind, "DOWNLOADED", url=url, http=http, file_type=kind)
            else:
                self.record(doi, channel, kind, "RESUME_CACHED_FILE", url=url, file_type=kind)
            if kind == "pdf":
                relation = ""
                reference_name = paper.get("pdf_local_filename", "")
                if (channel == "OPENALEX_CONTENT_API" and paper["id"] in {"A09", "A10", "A12"}
                        and paper.get("pdf_version") == "submittedVersion" and reference_name):
                    reference = self.root / reference_name
                    if reference.is_file() and has_pdf_header(target):
                        try:
                            relation = manuscript_relation(target, reference)
                        except (RuntimeError, ValueError):
                            relation = "UNREADABLE_TEXT"
                        self.record(doi, channel, "cached_vs_prior_preprint", relation,
                                    url=url, file_type=kind)
                # Catalog PDF source is deliberately a host-only stable link for dynamic/authenticated URLs.
                state, version, page_count, sha = archive_pdf(
                    self.catalog, target, paper, candidate.version, public_url(url),
                    candidate.license, channel, archive=archive, relation=relation,
                )
                detail = str(page_count) + " pages"
            else:
                xml_evidence(target, doi, paper["title"], self.catalog.norm, metadata_only=kind == "metadata")
                state = "ARTICLE_METADATA_VERIFIED" if kind == "metadata" else "FULLTEXT_XML_VERIFIED"
                version, sha, detail = candidate.version, digest(target), ""
            self.record(doi, channel, kind, state, url=url, file_type=kind, version=version,
                        license_id=candidate.license, sha=sha, detail=detail)
            return state, version
        except RetrievalError as error:
            if target.is_file():
                quarantine = target.with_suffix(target.suffix + ".rejected")
                target.replace(quarantine)
            return self.fail(doi, channel, kind, url, error, kind), ""

    def check_inbox(self, paths, source):
        papers = {i: (p["doi"], p["title"]) for i, p in enumerate(self.rows, 1)}
        for argument in paths:
            path = Path(argument)
            if not path.exists():
                raise SystemExit("Missing inbox: " + str(path))
            files = sorted(path.iterdir()) if path.is_dir() else [path]
            for file in files:
                if not file.is_file():
                    continue
                def ingest(member):
                    if member.suffix.lower() == ".pdf":
                        result = self.browser.import_pdf(member, papers, source)
                        fields = result.split()
                        state = fields[0]
                        if state in {"IMPORTED", "ALREADY_IMPORTED", "ALREADY_VERIFIED"}:
                            paper = next(p for p in self.rows if p["id"] == fields[1])
                            self.record(paper["doi"], source, "inbox", state, file_type="pdf", sha=fields[-1])
                        else:
                            self.record("", source, "inbox", state, file_type="pdf")
                    if member.suffix.lower() == ".xml":
                        if member.stat().st_size > ARTIFACT_LIMIT["xml"]:
                            self.record("", source, "inbox", "REJECTED", file_type="xml", detail="OBJECT_TOO_LARGE")
                            return
                        for paper in self.rows:
                            try:
                                xml_evidence(member, paper["doi"], paper["title"], self.catalog.norm)
                            except RetrievalError:
                                continue
                            sha = digest(member)
                            target = self.private / (sha + ".inbox.xml")
                            if not target.is_file():
                                copy2(member, target)
                            self.record(paper["doi"], source, "inbox", "FULLTEXT_XML_VERIFIED",
                                        file_type="xml", version="unknownVersion", sha=sha)
                            return
                        self.record("", source, "inbox", "REJECTED", file_type="xml", detail="NO_VERIFIED_BODY_AND_IDENTITY")
                if file.suffix.lower() == ".zip":
                    try:
                        with TemporaryDirectory() as directory:
                            import_zip(file, ingest, Path(directory))
                    except RetrievalError as error:
                        self.record("", source, "inbox", "REJECTED", file_type="zip", detail=error.reason)
                elif file.suffix.lower() in {".pdf", ".xml"}:
                    ingest(file)

    def open_manuscript(self, paper):
        doi = paper["doi"]
        route = "ELSEVIER_OPEN_MANUSCRIPT"
        transport = self.transport(doi, route, "public_landing", OPEN_MANUSCRIPT)
        def inspect():
            from urllib.parse import urljoin, urlsplit
            with transport.response(OPEN_MANUSCRIPT) as response:
                transport.check(response)
                contents = bytearray()
                for chunk in response.iter_content(65536):
                    contents.extend(chunk)
                    if len(contents) > 4_000_000:
                        raise RetrievalError("LANDING_TOO_LARGE")
                soup = BeautifulSoup(contents, "html.parser")
                for element in soup.find_all("a", href=True):
                    if "view open manuscript" not in element.get_text(" ", strip=True).lower():
                        continue
                    link = urljoin(OPEN_MANUSCRIPT, element["href"])
                    if urlsplit(link).scheme == "https" and (urlsplit(link).hostname or "").endswith(".sciencedirect.com"):
                        return link
                raise RetrievalError("PUBLIC_MANUSCRIPT_LINK_NOT_EXPOSED")
        try:
            link = transport.retry(inspect, attempts=2)
            return [Candidate(link, "acceptedVersion", "Public author manuscript; exact reuse terms unconfirmed", route)]
        except RetrievalError as error:
            self.fail(doi, route, "public_landing", OPEN_MANUSCRIPT, error)
            return []

    def repositories(self, paper, record):
        doi = paper["doi"]
        locations = list(CURATED.get(doi, []))
        if doi == M01:
            locations.extend(self.open_manuscript(paper))
            locations.append(Candidate(M01_MANUSCRIPT_LINK, "acceptedVersion",
                                       "Public publisher manuscript", "ELSEVIER_OPEN_MANUSCRIPT"))
        locations.extend(candidates(record, "OPENALEX_OA_LOCATION"))
        oa = record.get("open_access") or {}
        if oa.get("oa_status") in {"gold", "hybrid", "bronze"}:
            index = self.catalog.doi_list.index(doi) + 1
            crossref_path = self.catalog.private / "meta" / f"{index:02}.json"
            if crossref_path.is_file():
                crossref = json.loads(crossref_path.read_text(encoding="utf-8")).get("crossref", {}).get("message", {})
                if crossref.get("DOI", "").lower() == doi:
                    links = [link for link in crossref.get("link", [])
                             if link.get("content-type") == "application/pdf"
                             and (link.get("URL") or "").startswith("https://")]
                    locations.extend(Candidate(link["URL"], "publishedVersion",
                                               "Publisher OA; exact reuse terms unconfirmed",
                                               "CROSSREF_PUBLISHER_OA_LINK") for link in links)
        if self.email:
            transport = self.transport(doi, "UNPAYWALL", "lookup", "https://api.unpaywall.org")
            try:
                result = unpaywall(transport, doi, self.email)
                links = candidates(result, "UNPAYWALL")
                locations.extend(links)
                self.record(doi, "UNPAYWALL", "lookup", "OA_AVAILABLE" if links else "NOT_AVAILABLE",
                            url="https://api.unpaywall.org", detail=f"{len(links)} unique eligible PDF locations")
            except RetrievalError as error:
                self.fail(doi, "UNPAYWALL", "lookup", "https://api.unpaywall.org", error)
        else:
            self.record(doi, "UNPAYWALL", "lookup", "USER_ACTION_REQUIRED", detail="UNPAYWALL_EMAIL not configured; no request sent")
        if not locations:
            self.record(doi, "PUBLIC_OA_DISCOVERY", "pdf_locations", "NOT_AVAILABLE",
                        detail="No direct PDF candidate from configured public sources")
        urls = set()
        accepted = False
        for candidate in locations:
            if candidate.url in urls:
                continue
            urls.add(candidate.url)
            state, _ = self.fetch(paper, candidate)
            if state == "PDF_VERIFIED":
                return True
            accepted |= state == "ACCEPTED_MANUSCRIPT_VERIFIED"
        return accepted

    def elsevier(self, pending):
        pending = [paper for paper in pending if paper["doi"].startswith("10.1016/")]
        papers = {paper["doi"]: paper for paper in self.rows}
        controls = [papers[doi] for doi in (D01, D07, D03)]
        queue = {paper["doi"]: paper for paper in [*controls, *pending]}
        if not self.elsevier_key:
            for paper in queue.values():
                self.record(paper["doi"], "ELSEVIER_API", "permission", "ACCOUNT_AUTH_REQUIRED",
                            detail="ELSEVIER_API_KEY not configured; authenticated request not sent")
            return
        source = Elsevier(self.elsevier_key, self.elsevier_token)
        self.elsevier_rate_limited = False
        candidate = Candidate(ELSEVIER, "publishedVersion", "Official API institutional reading copy", "ELSEVIER_API")
        for paper in queue.values():
            control = paper["doi"] in (D01, D07, D03)
            kinds = ("metadata", "pdf", "xml") if control else ("pdf", "xml")
            for kind in kinds:
                archive = paper.get("status") not in {"ACQUIRED_VERIFIED", "EXISTING_VERIFIED"}
                state, _ = self.fetch(paper, candidate, kind, api=source, archive=archive and paper["doi"] != D01)
                if state in ELSEVIER_STOP or self.elsevier_rate_limited:
                    return
                # A DOI-specific denial, representation failure or transient failure only
                # affects that request. A verified PDF suffices for other pending DOI rows.
                if not control and state in VALID_PDF:
                    break

    def cache_content(self, pending, metadata, max_calls, *, require_pilot=False):
        if not max_calls:
            return
        pending = sorted(pending, key=lambda item: item["id"] != "A05")
        eligible = [(paper, extension, openalex_url(metadata[paper["doi"]], extension))
                    for paper in pending for extension in ("pdf", "grobid-xml")]
        eligible = [(paper, extension, url) for paper, extension, url in eligible if url]
        if not eligible:
            return
        route = "OPENALEX_CONTENT_API"
        if not self.openalex_key:
            for paper, extension, url in eligible:
                self.record(paper["doi"], route, extension, "API_AUTH_REQUIRED", url=url,
                            detail="OPENALEX_API_KEY not configured")
            return
        budget_file = self.private / "openalex_content_budget.json"
        day = datetime.now(timezone.utc).date().isoformat()
        stored = json.loads(budget_file.read_text(encoding="utf-8")) if budget_file.is_file() else {}
        spent = stored.get("requests", 0) if stored.get("day") == day else 0
        cooldown = stored.get("retry_after_epoch", 0)
        resolved = set()
        pilot = next((paper["doi"] for paper in pending if paper["id"] == "A05"), "")
        for paper, extension, url in eligible:
            doi = paper["doi"]
            if require_pilot and pilot and doi != pilot and pilot not in resolved:
                self.record(doi, route, "pilot", "USER_ACTION_REQUIRED",
                            detail="A05 cache pilot did not produce an independently verified PDF")
                return
            if doi in resolved:
                continue
            if spent >= max_calls or time.time() < cooldown:
                self.record(doi, route, extension, "USER_ACTION_REQUIRED", url=url,
                            detail="Local free-tier request cap or retry cooldown")
                return
            rate_url = "https://api.openalex.org/rate-limit"
            try:
                rate = self.transport(doi, route, "free_budget", rate_url).metadata(
                    rate_url, {"api_key": self.openalex_key}, attempts=1
                )["rate_limit"]
                # Use the first free USD only, even if the account also has prepaid credit.
                remaining = float(rate["daily_remaining_usd"])
                used = float(rate["daily_used_usd"])
                if not (0 <= used <= 0.98 and remaining >= 0.01):
                    self.record(doi, route, "free_budget", "USER_ACTION_REQUIRED", url=rate_url,
                                detail="Free daily budget exhausted or insufficient")
                    return
            except RetrievalError as error:
                self.fail(doi, route, "free_budget", rate_url, error)
                return
            except (KeyError, TypeError, ValueError):
                self.record(doi, route, "free_budget", "NOT_AVAILABLE", url=rate_url,
                            detail="Could not determine free budget; no content call sent")
                return
            self.record(doi, route, "free_budget", "FREE_BUDGET_CONFIRMED",
                        url=rate_url, detail="Documented rate-limit fields parsed; paid balance excluded")
            spent += 1
            atomic_json(budget_file, {"day": day, "requests": spent})
            state, _ = self.fetch(
                paper, Candidate(url, "unknownVersion", "OA cache; exact copy license unconfirmed", route),
                "pdf" if extension == "pdf" else "xml", params={"api_key": self.openalex_key}, attempts=1,
                archive=paper.get("status") not in {"ACQUIRED_VERIFIED", "EXISTING_VERIFIED"},
            )
            if state in VALID_PDF:
                resolved.add(doi)
            if state in {"API_AUTH_REQUIRED", "API_ENTITLEMENT_DENIED", "TEMPORARY_FAILURE"}:
                if state == "TEMPORARY_FAILURE":
                    atomic_json(budget_file, {"day": day, "requests": spent,
                                              "retry_after_epoch": time.time() + 3600})
                return

    def zenodo(self):
        transport = self.transport(M03, "ZENODO_PUBLIC_DATA", "record", ZENODO)
        try:
            data = transport.metadata(ZENODO)
        except RetrievalError as error:
            self.fail(M03, "ZENODO_PUBLIC_DATA", "record", ZENODO, error)
            return
        if str(data.get("id")) != "6451775":
            self.fail(M03, "ZENODO_PUBLIC_DATA", "record", ZENODO, RetrievalError("ZENODO_RECORD_MISMATCH"))
            return
        folder = self.root / "supplementary" / "M03_zenodo6451775"
        folder.mkdir(parents=True, exist_ok=True)
        license_id = (data.get("metadata", {}).get("license") or {}).get("id", "")
        for item in data.get("files", []):
            name = item["key"]
            expected = int(item["size"])
            url = item["links"]["self"]
            if name not in M03_FILES:
                if name in ("EBSD.zip", "Coaxial_Monitoring.zip"):
                    self.record(M03, "ZENODO_PUBLIC_DATA", name, "DEFERRED_OUTSIDE_HARDNESS_AUDIT",
                                url=ZENODO, license_id=license_id, detail=f"{expected} bytes")
                continue
            if url != ZENODO + "/files/" + name + "/content" or expected > 25_000_000:
                continue
            path = folder / name
            try:
                if not path.is_file():
                    http = transport.download(url, path, max_bytes=expected)
                    self.record(M03, "ZENODO_PUBLIC_DATA", name, "DOWNLOADED", url=url, http=http)
                if path.stat().st_size != expected or "md5:" + digest(path, "md5") != item["checksum"]:
                    path.replace(path.with_suffix(path.suffix + ".rejected"))
                    raise RetrievalError("ZENODO_SIZE_OR_CHECKSUM_MISMATCH")
                sha = digest(path)
                self.record(M03, "ZENODO_PUBLIC_DATA", name, "SUPPLEMENT_VERIFIED", url=url,
                            sha=sha, license_id=license_id, detail=f"{expected} bytes; upstream MD5 matched")
                self.supp[name] = dict(
                    id="M03", doi=M03, kind="data_attachment", source=url,
                    evidence="Zenodo 6451775; source MD5 matched; " + license_id, status="LOCAL_ASSET_RETRIEVED",
                    local_filename=path.relative_to(self.root).as_posix(), sha256=sha, bytes=expected,
                )
            except RetrievalError as error:
                self.fail(M03, "ZENODO_PUBLIC_DATA", name, url, error)
