"""Focused acceptance tests for the V2 boundary cases."""
from pathlib import Path
import re

import pymupdf
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch
from zipfile import ZipFile

from .intake import identify_version, import_zip, manuscript_relation, pdf_version, xml_evidence
from .sources import D01, D03, D07, Candidate, Elsevier, candidates, openalex_url, unpaywall
from .transport import RetrievalError, Transport, public_url
from .workflow import Workflow


class Response:
    def __init__(self, code, headers, chunks=()):
        self.status_code = code
        self.headers = headers
        self.chunks = chunks

    @property
    def is_redirect(self):
        return self.status_code == 302

    def close(self):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def iter_content(self, _size):
        for chunk in self.chunks:
            if isinstance(chunk, BaseException):
                raise chunk
            yield chunk


class TransportTests(unittest.TestCase):
    def test_resume_after_interruption(self):
        with TemporaryDirectory() as directory:
            target = Path(directory) / "paper.pdf"
            server = Mock()
            server.request.side_effect = [
                Response(200, {"ETag": '"version"', "Content-Length": "6"}, [b"abc", KeyboardInterrupt()]),
                Response(206, {"ETag": '"version"', "Content-Range": "bytes 3-5/6"}, [b"def"]),
            ]
            events = Mock()
            url = "https://example.org/article.pdf"
            with self.assertRaises(KeyboardInterrupt):
                Transport(events, session=server).download(url, target)
            self.assertFalse(target.exists())
            self.assertEqual(target.with_suffix(".pdf.part").read_bytes(), b"abc")
            Transport(events, session=server).download(url, target)
            sent = server.request.call_args.kwargs["headers"]
            self.assertEqual((sent["Range"], sent["If-Range"]), ("bytes=3-", '"version"'))
            self.assertEqual(target.read_bytes(), b"abcdef")
            self.assertFalse(target.with_suffix(".pdf.part").exists())
            events.assert_any_call("RESUMED_BYTES", 206, "3")

    def test_http_403_stops(self):
        session = Mock()
        session.request.return_value = Response(403, {})
        transport = Transport(Mock(), session=session, sleep=Mock())
        with self.assertRaises(RetrievalError) as raised:
            transport.metadata("https://example.org/work")
        self.assertEqual(raised.exception.status, 403)
        session.request.assert_called_once()

    def test_retry_after_and_bounded_retries(self):
        session = Mock()
        session.request.return_value = Response(429, {"Retry-After": "3600"})
        sleep = Mock()
        transport = Transport(Mock(), session=session, sleep=sleep)
        with self.assertRaises(RetrievalError) as raised:
            transport.metadata("https://example.org/work", attempts=4)
        self.assertEqual(raised.exception.retry_after, 3600)
        sleep.assert_not_called()
        session.request.assert_called_once()
        session.reset_mock()
        session.request.return_value = Response(503, {})
        with self.assertRaises(RetrievalError):
            transport.metadata("https://example.org/work", attempts=4)
        self.assertEqual(session.request.call_count, 4)

    def test_redirect_drops_credentials(self):
        session = Mock()
        session.request.side_effect = [
            Response(302, {"Location": "https://cdn.example.org/test?ticket=opaque"}),
            Response(200, {}),
        ]
        transport = Transport(Mock(), session=session)
        with transport.response("https://api.example.org/secure",
                                {"X-ELS-APIKey": "example", "Accept": "application/pdf"},
                                {"api_key": "private"}):
            pass
        redirected = session.request.call_args.kwargs
        self.assertEqual(redirected["headers"], {"Accept": "application/pdf"})
        self.assertIsNone(redirected["params"])
        self.assertEqual(public_url("https://cdn.example.org/opaque?ticket=opaque"), "https://cdn.example.org")


class SourceTests(unittest.TestCase):
    def test_unpaywall_blank_never_sends_request(self):
        transport = Mock()
        for value in ("", "not-an-email"):
            with self.assertRaisesRegex(RetrievalError, "UNPAYWALL_EMAIL"):
                unpaywall(transport, D01, value)
        transport.metadata.assert_not_called()

    def test_unpaywall_all_pdf_sources_with_versions(self):
        first = {"url_for_pdf": "https://example.org/one.pdf", "version": "acceptedVersion"}
        second = {"url_for_pdf": "https://example.org/two.pdf", "version": "publishedVersion"}
        third = {"url_for_pdf": "https://example.org/three.pdf", "version": "submittedVersion"}
        record = {"best_oa_location": first, "oa_locations": [first, second, third, {"url": "https://example.org"}]}
        result = candidates(record, "UNPAYWALL")
        self.assertEqual([x.version for x in result], ["publishedVersion", "acceptedVersion", "submittedVersion"])

    def test_content_url_requires_correct_work_host_and_format(self):
        record = {"id": "https://openalex.org/W123", "has_content": {"pdf": True, "grobid_xml": True},
                  "content_urls": {"pdf": "https://other.example.org/works/W123.pdf"}}
        self.assertEqual(openalex_url(record, "pdf"), "")
        self.assertEqual(openalex_url(record, "grobid-xml"),
                         "https://content.openalex.org/works/W123.grobid-xml")

    def test_elsevier_request_parameters(self):
        api = Elsevier("example-key", "example-token")
        transport = Mock()
        api.request(transport, D01, "pdf", Path("sample.pdf"))
        args, kwargs = transport.download.call_args
        self.assertTrue(args[0].endswith(D01))
        self.assertEqual(kwargs["headers"]["Accept"], "application/pdf")
        self.assertEqual(kwargs["params"], {"view": "FULL"})
        self.assertFalse(kwargs["redirects"])

    def test_format_entitlement_and_positive_control_gate(self):
        flow = object.__new__(Workflow)
        flow.rows = [{"doi": doi} for doi in (D01, D07, D03, "10.1016/another")]
        flow.elsevier_key = "example-key"
        flow.elsevier_token = ""
        flow.fetch = Mock(side_effect=[
            ("ARTICLE_METADATA_VERIFIED", ""), ("ARTICLE_ENTITLEMENT_DENIED", ""),
            ("FULLTEXT_XML_VERIFIED", ""), ("ARTICLE_METADATA_VERIFIED", ""),
            ("PDF_VERIFIED", ""), ("FULLTEXT_XML_VERIFIED", ""),
            ("ARTICLE_ENTITLEMENT_DENIED", ""), ("ARTICLE_ENTITLEMENT_DENIED", ""),
            ("ARTICLE_FORMAT_UNAVAILABLE", ""), ("PDF_VERIFIED", ""),
        ])
        flow.elsevier(flow.rows[1:])
        self.assertEqual(
            [(x.args[0]["doi"], x.args[2]) for x in flow.fetch.call_args_list],
            [(doi, kind) for doi in (D01, D07, D03) for kind in ("metadata", "pdf", "xml")]
            + [("10.1016/another", "pdf")],
        )
        self.assertFalse(flow.fetch.call_args_list[1].kwargs["archive"])

    def test_confirmed_account_scope_stops_future_requests(self):
        flow = object.__new__(Workflow)
        flow.rows = [{"doi": doi} for doi in (D01, D07, D03)]
        flow.elsevier_key = "example-key"
        flow.elsevier_token = ""
        flow.fetch = Mock(return_value=("ACCOUNT_API_ENTITLEMENT_DENIED", ""))
        flow.elsevier(flow.rows)
        flow.fetch.assert_called_once()

    def test_elsevier_ambiguous_403_is_article_scope(self):
        reason = b"<service-error><status><statusCode>AUTHORIZATION_ERROR</statusCode><statusText>Insufficient for access to this resource</statusText></status></service-error>"
        with self.assertRaisesRegex(RetrievalError, "ARTICLE_ENTITLEMENT_DENIED"):
            Elsevier.check_response(Response(403, {}, [reason]))
        with self.assertRaisesRegex(RetrievalError, "ACCOUNT_API_ENTITLEMENT_DENIED"):
            Elsevier.check_response(Response(403, {}, [
                b"<service-error><status>API key is not authorized to access this API</status></service-error>"
            ]))
        with self.assertRaisesRegex(RetrievalError, "ARTICLE_FORMAT_UNAVAILABLE"):
            Elsevier.check_response(Response(406, {}))

    def test_elsevier_401_requires_explicit_authentication_evidence(self):
        with self.assertRaisesRegex(RetrievalError, "ARTICLE_ENTITLEMENT_DENIED"):
            Elsevier.check_response(Response(401, {}, [
                b"<service-error><status>Insufficient privileges for access to this resource</status></service-error>"
            ]))
        with self.assertRaisesRegex(RetrievalError, "ACCOUNT_AUTH_REQUIRED"):
            Elsevier.check_response(Response(401, {}, [
                b"<service-error><status>Invalid API key</status></service-error>"
            ]))

    def test_existing_milestone_body_resumes_without_network(self):
        paper = {"doi": D01}
        flow = object.__new__(Workflow)
        flow.catalog = Mock()
        flow.record = Mock()
        flow.transport = Mock()
        with TemporaryDirectory() as directory:
            flow.private = Path(directory)
            data = Candidate("https://example.org/paper", "publishedVersion", "", "OPEN_REPOSITORY")
            with patch("phase1b_literature.fetch_v2.workflow.archive_pdf",
                       return_value=("PDF_VERIFIED", "publishedVersion", 12, "a" * 64)):
                def fake_download(url, target, **kwargs):
                    target.write_bytes(b"validated fixture")
                    return 200
                flow.transport.return_value.download.side_effect = fake_download
                self.assertEqual(flow.fetch(paper, data)[0], "PDF_VERIFIED")
                self.assertEqual(flow.fetch(paper, data)[0], "PDF_VERIFIED")
            flow.transport.return_value.download.assert_called_once()
            self.assertIn("RESUME_CACHED_FILE", [c.args[3] for c in flow.record.call_args_list])


class IntakeTests(unittest.TestCase):
    def test_same_article_version_markers_are_distinguished(self):
        self.assertEqual(identify_version("Title; author accepted manuscript; DOI " + D01, "publishedVersion"),
                         "acceptedVersion")
        self.assertEqual(identify_version("Title; preprint submitted to journal; DOI " + D01, "publishedVersion"),
                         "submittedVersion")
        self.assertEqual(identify_version("Title; Version: Published Version; DOI " + D01, "unknownVersion"),
                         "publishedVersion")
        self.assertEqual(identify_version("Version of Record: https://example.org (link only)", "acceptedVersion"),
                         "acceptedVersion")

    def test_submitted_journal_banner_beats_misleading_source_version(self):
        self.assertEqual(identify_version("Submitted to INFORMS Journal on Data Science manuscript", "publishedVersion"),
                         "submittedVersion")

    def test_same_text_with_different_pdf_metadata(self):
        with TemporaryDirectory() as directory:
            paths = [Path(directory) / f"copy-{i}.pdf" for i in range(2)]
            for index, path in enumerate(paths):
                with pymupdf.open() as doc:
                    for _ in range(4):
                        page = doc.new_page()
                        page.insert_textbox((30, 30, 570, 800), "Materials methods process grain " * 120)
                    doc.set_metadata({"title": f"Copy {index}"})
                    doc.save(path)
            self.assertNotEqual(paths[0].read_bytes(), paths[1].read_bytes())
            self.assertEqual(manuscript_relation(*paths), "SAME_NORMALIZED_TEXT")

    def test_year_and_journal_link_do_not_prove_publication_imprint(self):
        with TemporaryDirectory() as directory:
            file = Path(directory) / "manuscript.pdf"
            with pymupdf.open() as doc:
                page = doc.new_page()
                page.insert_text((20, 20), "Journal of Evidence Available online www.sciencedirect.com")
                doc.save(file)
            catalog = Mock()
            catalog.norm.side_effect = lambda s: re.sub(r"\W", "", s.lower())
            self.assertEqual(pdf_version(catalog, file, {"journal":"Journal of Evidence"}, "unknownVersion"),
                             "unknownVersion")

    def test_html_and_fake_pdf_are_rejected(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "fake.pdf"
            for contents in (b"<html>Access denied</html>", b"%PDF-1.7\nbut no document"):
                path.write_bytes(contents)
                with self.assertRaises(RetrievalError):
                    pdf_version(Mock(), path, {}, "publishedVersion")

    def test_zip_path_traversal_and_nested_archive_rejected(self):
        with TemporaryDirectory() as directory:
            parent = Path(directory)
            for name in ("../outside.pdf", "C:/absolute.pdf", "ok\\nested.xml", "normal/nested.zip"):
                with self.subTest(name=name):
                    path = parent / "test.zip"
                    with ZipFile(path, "w") as archive:
                        archive.writestr(name.replace(chr(92), "/"), "fixture")
                    if chr(92) in name:
                        path.write_bytes(path.read_bytes().replace(name.replace(chr(92), "/").encode(), name.encode()))
                    reader = Mock()
                    with self.assertRaisesRegex(RetrievalError, "ZIP_"):
                        import_zip(path, reader, parent)
                    reader.assert_not_called()

    def test_xml_requires_body_bibliography_and_identity(self):
        doi = D03
        title = "Known sample title"
        norm = lambda value: re.sub(r"[^a-z0-9]", "", value.lower())
        identity = f"<front><title>{title}</title><id>{doi}</id></front>"
        full = f"<article>{identity}" + "<body>" + ("<p>" + "sample text " * 100 + "</p>") * 4
        full += "</body><ref-list>" + "Reference " * 14 + "</ref-list></article>"
        with TemporaryDirectory() as directory:
            path = Path(directory) / "sample.xml"
            path.write_text(f"<article>{identity}<abstract>summary</abstract></article>", encoding="utf-8")
            with self.assertRaisesRegex(RetrievalError, "XML_FULL_BODY"):
                xml_evidence(path, doi, title, norm)
            path.write_text(full, encoding="utf-8")
            xml_evidence(path, doi, title, norm)
            with self.assertRaisesRegex(RetrievalError, "XML_DOI"):
                xml_evidence(path, D01, title, norm)


if __name__ == "__main__":
    unittest.main()
