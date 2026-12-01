"""Bridge to the original catalog, with explicit format/version checks."""
import csv
import json
from pathlib import PurePosixPath, PureWindowsPath
import re
from shutil import copy2
import stat
import xml.etree.ElementTree as ET
from zipfile import BadZipFile, ZipFile

import pymupdf

from .transport import RetrievalError, atomic_json


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def write_csv(path, rows, fields):
    temporary = path.with_suffix(".tmp")
    with temporary.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    temporary.replace(path)


def identify_version(head, declared):
    text = re.sub(r"\s+", " ", head)
    if re.search(r"\b(?:arxiv:\s*\d|preprint submitted to|submitted to (?:informs|siam|elsevier|springer|ieee|a journal)\b|version:\s*submitted version|this preprint is|preprints\.org|ssrn\.com/abstract=)\b", text, re.I):
        return "submittedVersion"
    if re.search(r"\b(?:journal pre-proof|author accepted manuscript|version:\s*accepted version|accepted manuscript)\b", text, re.I):
        return "acceptedVersion"
    if re.search(r"\bArticle in Press\b", text, re.I):
        return "publisherArticleInPress"
    if re.search(r"\b(?:This is the version of record|Version:\s*Published Version)\b", text, re.I):
        return "publishedVersion"
    return declared


def pdf_version(catalog, file, paper, declared):
    with file.open("rb") as stream:
        if not stream.read(8).startswith(b"%PDF-"):
            raise RetrievalError("PDF_MAGIC_MISMATCH")
    try:
        with pymupdf.open(file) as doc:
            head = "\n".join(doc[i].get_text() for i in range(min(len(doc), 2)))
    except (ValueError, RuntimeError) as error:
        raise RetrievalError(type(error).__name__) from None
    version = identify_version(head, declared)
    if version == "unknownVersion":
        imprint = catalog.norm(paper["journal"])
        normalized = catalog.norm(head)
        # Journal mentions and a DOI on their own also occur on author manuscripts.
        issue = re.search(r"\b(?:volume|vol\.?|issue)\s*\d+|\b\d{1,4}\s*\(20\d{2}\)\s*[a-z]?\d{3,}", head, re.I)
        copyright_line = re.search(r"(?:©|copyright)\s*(?:20\d\d|the author)|\bPublished by\b", head, re.I)
        if imprint and imprint in normalized and issue and copyright_line:
            version = "publishedVersion"
    return version


def manuscript_relation(candidate, reference):
    """Compare full normalized text independently of PDF bytes or line wrapping."""
    def text(path):
        with pymupdf.open(path) as document:
            return "\n".join(page.get_text() for page in document)
    def words(value):
        compact = re.sub(r"-\s*\n\s*(?=[a-z])", "", value, flags=re.I)
        compact = re.sub(r"(?m)^\s*\d{1,3}\s*$", "", compact)
        return re.findall(r"[^\W_]+", compact.casefold())
    first, second = words(text(candidate)), words(text(reference))
    if min(len(first), len(second)) < 500:
        return "INSUFFICIENT_TEXT"
    if first == second:
        return "SAME_NORMALIZED_TEXT"
    a = set(zip(*(first[offset:] for offset in range(5))))
    b = set(zip(*(second[offset:] for offset in range(5))))
    return "NEAR_MATCH_REQUIRES_VERSION_REVIEW" if len(a & b) / max(len(a), len(b)) >= 0.92 else "DISTINCT_TEXT_OR_LAYOUT"


def archive_pdf(catalog, path, paper, declared, url, license_id, channel, archive=True, relation=""):
    version = pdf_version(catalog, path, paper, declared)
    if relation == "SAME_NORMALIZED_TEXT":
        # Identical manuscript text is not evidence of a version-of-record imprint.
        version = "submittedVersion"
    elif relation == "NEAR_MATCH_REQUIRES_VERSION_REVIEW" and declared == "unknownVersion" and version != "submittedVersion":
        version = "unknownVersion"
    pages, sha, version, usable, identity, complete, _ = catalog.inspect_pdf(
        path, paper["doi"], paper["title"], version
    )
    if not identity:
        raise RetrievalError("PDF_DOI_OR_TITLE_MISMATCH")
    if not complete:
        raise RetrievalError("PDF_FULL_BODY_NOT_ESTABLISHED")
    if version == "submittedVersion":
        status = "PREPRINT_ONLY"
    elif version == "acceptedVersion" and usable:
        status = "ACCEPTED_MANUSCRIPT_VERIFIED"
    elif usable:
        status = "PDF_VERIFIED"
    else:
        status = "VERSION_UNVERIFIED"
    if archive:
        index = catalog.doi_list.index(paper["doi"]) + 1
        directory = catalog.private / "discovery" / f"{index:02}"
        directory.mkdir(parents=True, exist_ok=True)
        extra = directory / "extra.json"
        previous = json.loads(extra.read_text(encoding="utf-8")) if extra.is_file() else []
        name = "authorized-" + sha + ".pdf"
        already_listed = any(row.get("file") == name for row in previous)
        known = paper.get("pdf_sha256") == sha and paper.get("pdf_local_filename")
        if not (already_listed or known):
            if not (directory / name).is_file():
                copy2(path, directory / name)
            previous.append({"file": name, "url": url, "version": version, "license": license_id,
                             "channel": channel})
            atomic_json(extra, previous)
    return status, version, pages, sha


def qualified_name(node):
    return node.tag.rsplit("}", 1)[-1].split(":")[-1].lower()


def xml_evidence(path, doi, title, norm, metadata_only=False):
    content = path.read_bytes()
    if len(content) > 24_000_000 or re.search(rb"<!\s*ENTITY", content, re.I):
        raise RetrievalError("UNSAFE_XML")
    try:
        root = ET.fromstring(content)
    except (ET.ParseError, ValueError):
        raise RetrievalError("INVALID_XML") from None
    if qualified_name(root) not in {"tei", "full-text-retrieval-response", "article"}:
        raise RetrievalError("UNEXPECTED_XML_ROOT")
    headers = [node for node in root.iter()
               if qualified_name(node) in {"coredata", "teiheader", "front", "head"}]
    if not headers:
        raise RetrievalError("XML_HEADER_NOT_ESTABLISHED")
    identity = " ".join(" ".join(node.itertext()) for node in headers)
    if doi.lower() not in re.sub(r"\s+", "", identity).lower():
        raise RetrievalError("XML_DOI_MISMATCH")
    prefix = norm(title)[:48]
    if not prefix or prefix not in norm(identity):
        raise RetrievalError("XML_TITLE_MISMATCH")
    if metadata_only:
        return
    bodies = [node for node in root.iter() if qualified_name(node) in {"body", "sections"}]
    body = max((len(" ".join(node.itertext()).strip()) for node in bodies), default=0)
    paragraphs = max((sum(qualified_name(child) in {"p", "para", "simple-para"}
                          for child in node.iter()) for node in bodies), default=0)
    bibliography = any(qualified_name(node) in {"listbibl", "bibliography", "ref-list", "bibliography-sec"}
                       and len(" ".join(node.itertext()).strip()) > 100 for node in root.iter())
    if body < 3500 or paragraphs < 4 or not bibliography:
        raise RetrievalError("XML_FULL_BODY_NOT_ESTABLISHED")


def zip_entries(archive, allowed=(".pdf", ".xml")):
    members = archive.infolist()
    if len(members) > 250 or sum(member.file_size for member in members) > 500_000_000:
        raise RetrievalError("ZIP_SIZE_OR_COUNT_LIMIT")
    results = []
    seen = set()
    for member in members:
        name = member.orig_filename
        path = PurePosixPath(name)
        windows = PureWindowsPath(name)
        if (path.is_absolute() or windows.drive or "\\" in name or ":" in name or "\0" in name or ".." in path.parts
                or any(part.endswith((".", " ")) for part in path.parts)):
            raise RetrievalError("ZIP_PATH_REJECTED")
        if stat.S_ISLNK(member.external_attr >> 16) or member.flag_bits & 1:
            raise RetrievalError("ZIP_LINK_OR_ENCRYPTION")
        if member.is_dir():
            continue
        key = name.casefold()
        kind = stat.S_IFMT(member.external_attr >> 16)
        if (key in seen or kind not in (0, stat.S_IFREG) or path.suffix.lower() not in allowed
                or member.file_size > 100_000_000 or member.file_size > 100 * max(1, member.compress_size)):
            raise RetrievalError("ZIP_ENTRY_REJECTED")
        seen.add(key)
        results.append(member)
    if not results:
        raise RetrievalError("ZIP_HAS_NO_SUPPORTED_DOCUMENTS")
    return results


def import_zip(path, callback, temporary):
    try:
        with ZipFile(path) as archive:
            for index, member in enumerate(zip_entries(archive)):
                target = temporary / (str(index) + PurePosixPath(member.filename).suffix.lower())
                with archive.open(member) as source, target.open("wb") as destination:
                    while chunk := source.read(65536):
                        destination.write(chunk)
                callback(target)
    except (BadZipFile, NotImplementedError):
        raise RetrievalError("INVALID_ZIP") from None
