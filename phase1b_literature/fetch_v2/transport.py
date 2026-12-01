"""Bounded HTTPS with secret-free events and resumable, validated staging."""
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import hashlib
import ipaddress
import json
import re
import time
from urllib.parse import urljoin, urlsplit

import requests


class RetrievalError(Exception):
    def __init__(self, reason, status=None, retry_after=None):
        super().__init__(reason)
        self.reason = reason
        self.status = status
        self.retry_after = retry_after


def atomic_json(path, data):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(path)


def digest(path, algorithm="sha256"):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, algorithm).hexdigest()


def safe_url(url):
    parsed = urlsplit(url)
    host = parsed.hostname or ""
    if (parsed.scheme != "https" or "." not in host or parsed.username or parsed.password
            or parsed.port not in (None, 443) or host.endswith((".localhost", ".local", ".internal"))):
        raise RetrievalError("UNSAFE_HTTPS_TARGET")
    try:
        ipaddress.ip_address(host)
    except ValueError:
        return url
    raise RetrievalError("UNSAFE_HTTPS_TARGET")


def public_url(url):
    """Paths containing opaque signed tokens can also be sensitive."""
    try:
        parsed = urlsplit(url)
    except ValueError:
        return ""
    host = parsed.hostname or ""
    # Public reports use DOI, source host and labelled operation. Never export URL paths.
    return "https://" + host if host else ""


def retry_delay(value):
    if value:
        try:
            return max(0, int(value))
        except ValueError:
            try:
                date = parsedate_to_datetime(value)
                return max(0, int((date - datetime.now(timezone.utc)).total_seconds()) + 1)
            except (ValueError, TypeError, OverflowError):
                pass
    return 60


class Transport:
    def __init__(self, event, session=None, sleep=time.sleep):
        self.event = event
        self.session = session or requests.Session()
        self.sleep = sleep

    def response(self, url, headers=None, params=None, redirects=True, method="GET"):
        for hop in range(6):
            safe_url(url)
            response = self.session.request(
                method, url, headers=headers, params=params, allow_redirects=False,
                timeout=(7, 16), stream=True,
            )
            if not response.is_redirect or not redirects:
                return response
            url = urljoin(url, response.headers["Location"])
            response.close()
            # Credentials are scoped to the original request, even across same-host redirects.
            headers = {key: val for key, val in (headers or {}).items()
                       if key.lower() in {"accept", "accept-encoding", "range", "if-range"}}
            params = None
        raise RetrievalError("REDIRECT_LIMIT")

    def retry(self, operation, *, attempts=4):
        """Initial request plus at most three retries."""
        for index in range(attempts):
            try:
                return operation()
            except (requests.RequestException, RetrievalError) as error:
                failure = error if isinstance(error, RetrievalError) else RetrievalError(type(error).__name__)
                retryable = (isinstance(error, requests.RequestException)
                             or failure.status in (429, 500, 502, 503, 504))
                wait = failure.retry_after if failure.retry_after is not None else 2 ** index
                if not retryable or index + 1 == attempts or wait > 8:
                    raise failure from None
                self.event("RETRY", failure.status, failure.reason)
                self.sleep(wait)

    @staticmethod
    def check(response):
        code = response.status_code
        if code in (200, 206):
            return
        wait = retry_delay(response.headers.get("Retry-After")) if code == 429 else None
        raise RetrievalError("HTTP_" + str(code), code, wait)

    def metadata(self, url, params=None, method="GET", attempts=2):
        def attempt():
            with self.response(url, params=params, method=method) as response:
                self.check(response)
                if method == "HEAD":
                    return response.status_code
                length = response.headers.get("Content-Length")
                if length and int(length) > 2_000_000:
                    raise RetrievalError("METADATA_TOO_LARGE")
                chunks = bytearray()
                for chunk in response.iter_content(65536):
                    chunks.extend(chunk)
                    if len(chunks) > 2_000_000:
                        raise RetrievalError("METADATA_TOO_LARGE")
                try:
                    return json.loads(chunks)
                except ValueError:
                    raise RetrievalError("INVALID_METADATA_JSON") from None
        return self.retry(attempt, attempts=attempts)

    def download(self, url, target, *, headers=None, params=None, redirects=True, max_bytes=100_000_000,
                 attempts=4, check_response=None):
        """Resume only a known-length identity-encoded response with a strong ETag."""
        part = target.with_suffix(target.suffix + ".part")
        state_path = part.with_suffix(part.suffix + ".json")
        def attempt():
            state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.is_file() else {}
            offset = part.stat().st_size if part.is_file() else 0
            if not (state.get("etag") and 0 < offset < state.get("total", 0)):
                offset = 0
            request_headers = {"Accept-Encoding": "identity", **(headers or {})}
            if offset:
                request_headers.update(Range=f"bytes={offset}-", **{"If-Range": state["etag"]})
            with self.response(url, request_headers, params, redirects) as response:
                if response.status_code == 416 and offset:
                    part.unlink(missing_ok=True)
                    state_path.unlink(missing_ok=True)
                    raise RetrievalError("RANGE_RESTART", 503)
                (check_response or self.check)(response)
                etag = response.headers.get("ETag", "")
                compressed = response.headers.get("Content-Encoding", "identity") != "identity"
                size = response.headers.get("Content-Length")
                total = int(size) if size and not compressed else 0
                if response.status_code == 206:
                    match = re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)", response.headers.get("Content-Range", ""))
                    if (not offset or not match or int(match[1]) != offset
                            or int(match[3]) != state["total"] or etag != state["etag"] or compressed):
                        part.unlink(missing_ok=True)
                        state_path.unlink(missing_ok=True)
                        raise RetrievalError("RANGE_MISMATCH", 503)
                    total = int(match[3])
                    self.event("RESUMED_BYTES", 206, str(offset))
                else:
                    offset = 0
                    # Truncate stale bytes before publishing new resume metadata.
                    part.write_bytes(b"")
                if total > max_bytes:
                    raise RetrievalError("OBJECT_TOO_LARGE")
                if compressed or not etag.startswith('"'):
                    etag = ""
                atomic_json(state_path, {"etag": etag, "total": total})
                written = offset
                with part.open("ab") as stream:
                    for chunk in response.iter_content(65536):
                        written += len(chunk)
                        if written > max_bytes:
                            raise RetrievalError("OBJECT_TOO_LARGE")
                        stream.write(chunk)
                if not written or total and written != total:
                    raise RetrievalError("INCOMPLETE_BODY", 503)
                part.replace(target)
                state_path.unlink(missing_ok=True)
                return response.status_code
        return self.retry(attempt, attempts=attempts)
