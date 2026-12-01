"""Public OA discovery and official API request definitions."""
from dataclasses import dataclass
from urllib.parse import quote
import xml.etree.ElementTree as ET

from .transport import RetrievalError, Transport, safe_url


ELSEVIER = "https://api.elsevier.com"
OPENALEX_META = "https://api.openalex.org"
OPENALEX_CONTENT = "https://content.openalex.org"
OPEN_MANUSCRIPT = "https://www.sciencedirect.com/science/article/pii/S2214860418308443"
M01_MANUSCRIPT_LINK = "https://www.sciencedirect.com/science/article/am/pii/S2214860418308443"
D01 = "10.1016/j.mtcomm.2024.108615"
D03 = "10.1016/j.matlet.2026.140165"
D07 = "10.1016/j.jmrt.2025.02.239"
M03 = "10.1016/j.mtla.2022.101643"
M01 = "10.1016/j.addma.2019.03.019"
ZENODO = "https://zenodo.org/api/records/6451775"
PRIORITY = ("M03", "D07", "M04", "M07", "A05", "A11", "C01", "C02", "C05", "C06", "M01")
M03_FILES = frozenset(("README.txt", "Hardness.zip", "Figures.zip", "Thermal_Field_Calculation.zip", "DSC.zip"))


@dataclass(frozen=True)
class Candidate:
    url: str
    version: str
    license: str
    route: str


CURATED = {
    M03: [
        Candidate("https://eprints.whiterose.ac.uk/id/eprint/194034/3/1-s2.0-S2589152922003246-main.pdf",
                  "publishedVersion", "CC BY 4.0", "OPEN_REPOSITORY_WHITE_ROSE"),
        Candidate("https://wrap.warwick.ac.uk/id/eprint/172485/1/WRAP-hardness-variation-inconel-718-produced-laser-directed-energy-deposition-West-2022.pdf",
                  "publishedVersion", "CC BY 4.0", "OPEN_REPOSITORY_WARWICK"),
    ],
    "10.1016/j.commatsci.2025.114407": [
        Candidate("https://publica-rest.fraunhofer.de/server/api/core/bitstreams/8246da49-6909-42fc-a8ba-794a0fefde5b/content",
                  "publishedVersion", "repository open access; publisher license to verify", "OPEN_REPOSITORY_FRAUNHOFER"),
    ],
}


def normalized_version(value):
    values = {
        "publishedversion": "publishedVersion", "acceptedversion": "acceptedVersion",
        "submittedversion": "submittedVersion", "published": "publishedVersion",
        "accepted": "acceptedVersion", "submitted": "submittedVersion",
    }
    return values.get(str(value or "").lower(), "unknownVersion")


def candidates(record, route):
    if route == "UNPAYWALL":
        items = [record.get("best_oa_location"), *(record.get("oa_locations") or [])]
    else:
        items = [record.get("best_oa_location"), *(record.get("locations") or [])]
    unique = {}
    for item in items:
        if not item or (route == "OPENALEX_OA_LOCATION" and not item.get("is_oa")):
            continue
        url = item.get("url_for_pdf") or item.get("pdf_url")
        if not url:
            continue
        try:
            safe_url(url)
        except (ValueError, RetrievalError):
            continue
        version = normalized_version(item.get("version"))
        license_id = str(item.get("license") or "")
        # Provider license values are identifiers, never arbitrary URLs or metadata strings.
        license_name = license_id if license_id and len(license_id) < 60 and ":" not in license_id else "OA link; exact license unconfirmed"
        candidate = Candidate(url, version, license_name, route)
        unique.setdefault(url, candidate)
    priorities = {"publishedVersion": 0, "acceptedVersion": 1, "unknownVersion": 2, "submittedVersion": 3}
    return sorted(unique.values(), key=lambda value: priorities[value.version])


def openalex_metadata(transport, doi, key=""):
    params = {
        "select": "id,doi,open_access,best_oa_location,locations,has_content,content_urls",
    }
    if key:
        params["api_key"] = key
    result = transport.metadata(OPENALEX_META + "/works/https://doi.org/" + quote(doi, safe="/"), params)
    if str(result.get("doi", "")).lower() != "https://doi.org/" + doi.lower():
        raise RetrievalError("OPENALEX_DOI_MISMATCH")
    return result


def openalex_url(record, extension):
    work_id = str(record.get("id") or "").rsplit("/", 1)[-1]
    if not (work_id.startswith("W") and work_id[1:].isascii() and work_id[1:].isdigit()):
        return ""
    name = "pdf" if extension == "pdf" else "grobid_xml"
    content = (record.get("content_urls") or {}).get(name, "")
    expected = OPENALEX_CONTENT + "/works/" + work_id + "." + extension
    if (record.get("has_content") or {}).get(name) is not True:
        return ""
    return expected if not content or content == expected else ""


def unpaywall(transport, doi, email):
    if not email or email.count("@") != 1 or any(char.isspace() for char in email):
        raise RetrievalError("MISSING_OR_INVALID_UNPAYWALL_EMAIL")
    result = transport.metadata("https://api.unpaywall.org/v2/" + quote(doi, safe="/"), {"email": email})
    if str(result.get("doi", "")).lower() != doi.lower():
        raise RetrievalError("UNPAYWALL_DOI_MISMATCH")
    return result


class Elsevier:
    def __init__(self, key, inst_token=""):
        self.headers = {"X-ELS-APIKey": key}
        if inst_token:
            self.headers["X-ELS-Insttoken"] = inst_token

    def request(self, transport, doi, view, target):
        endpoint = ELSEVIER + "/content/article/doi/" + quote(doi, safe="/")
        accept = "application/pdf" if view == "pdf" else "text/xml"
        params = {"view": "META_ABS" if view == "metadata" else "FULL"}
        return transport.download(
            endpoint, target, headers={**self.headers, "Accept": accept},
            params=params, redirects=False, check_response=self.check_response, max_bytes=24_000_000 if view == "xml" else
            2_000_000 if view == "metadata" else 100_000_000,
        )


    @staticmethod
    def check_response(response):
        status = response.status_code
        if status in (400, 404, 406, 415):
            raise RetrievalError("ARTICLE_FORMAT_UNAVAILABLE", status)
        if status in (401, 403):
            # Elsevier documents 401 and 403 for multiple scopes. Read only a bounded error body,
            # and log only the resulting category, never the message or credential fields.
            contents = bytearray()
            for chunk in response.iter_content(2048):
                contents.extend(chunk)
                if len(contents) >= 8192:
                    break
            message = ""
            try:
                entry = ET.fromstring(contents)
                if entry.tag.rsplit("}", 1)[-1] == "service-error":
                    message = " ".join(entry.itertext()).lower()
            except ET.ParseError:
                pass
            api_denied = any(phrase in message for phrase in (
                "api key is not authorized to access this api",
                "api key does not have access to this api",
                "api key is not entitled to use this api",
            ))
            authentication_failed = any(phrase in message for phrase in (
                "api key is invalid", "invalid api key", "api key is missing",
                "no api key supplied", "institution token is invalid",
            ))
            if authentication_failed:
                category = "ACCOUNT_AUTH_REQUIRED"
            elif api_denied:
                category = "ACCOUNT_API_ENTITLEMENT_DENIED"
            else:
                category = "ARTICLE_ENTITLEMENT_DENIED"
            raise RetrievalError(category, status)
        Transport.check(response)
