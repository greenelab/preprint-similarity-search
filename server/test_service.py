"""Offline regression tests. Neither cloud credentials nor production data required."""
import json
import os
import pickle
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, patch

import numpy as np
import pandas as pd
import pymupdf
import requests
from werkzeug.exceptions import BadGateway

from sklearn.neighbors import KDTree

import document_downloader as provider


class WordVectors(dict):
    vector_size = 300


def tokens(text):
    return [SimpleNamespace(lemma_=word) for word in text.split()]


tokens.Defaults = SimpleNamespace(stop_words={"the"})


class SearchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Use the real on-disk layout and search code without opening local data.
        # Model weights and NLP are tested separately in Linux CI and staging.
        with TemporaryDirectory() as directory:
            data = Path(directory, "data")
            data.mkdir()
            cls.vectors = np.random.RandomState(17).normal(size=(40, 300))
            frame = pd.DataFrame(cls.vectors)
            frame.insert(0, "document", [f"PMC{i}" for i in range(len(frame))])
            frame.insert(0, "journal", [f"Journal{i}" for i in range(len(frame))])
            frame.to_csv(data / "journals.tsv", sep="\t", index=False)
            fixtures = {
                "kd_tree.pkl": KDTree(cls.vectors),
                "pmc_map.pkl": frame.document.to_dict(),
                "word_model.wv.pkl": WordVectors(protein=cls.vectors[5], cell=cls.vectors[9]),
            }
            for name, fixture in fixtures.items():
                (data / name).write_bytes(pickle.dumps(fixture))
            model = MagicMock()
            model.SAUCIE.return_value.get_embedding.return_value = [[1.0, 2.0]]
            modules = {"spacy": SimpleNamespace(load=lambda *a, **kw: tokens), "SAUCIE": model}
            previous = os.getcwd()
            try:
                os.chdir(directory)
                with patch.dict(sys.modules, modules):
                    import app_runner
                    import find_knn
                    import word_vectors
                    cls.api = app_runner
                    cls.search = find_knn
                    cls.words = word_vectors
            finally:
                os.chdir(previous)
        cls.client = cls.api.app.test_client()

    def setUp(self):
        self.api.get_doi_neighbors.cache.clear()

    def post(self, data, media="text/plain", **kwargs):
        return self.client.post("/text", data=data, content_type=media, **kwargs)

    def test_text_is_recomputed_and_never_echoed(self):
        with patch.object(self.search, "text_to_vector", wraps=self.words.text_to_vector) as convert:
            for _ in range(2):
                response = self.post("protein")
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.headers["Cache-Control"], "no-store")
                self.assertNotIn(b"protein", response.data)
                self.assertEqual(response.json["paper_neighbors"][0]["pmcid"], "PMC5")
                self.assertEqual(len(response.json["journal_neighbors"]), 10)
                self.assertEqual(set(response.json["coordinates"]), {"x", "y"})
            self.assertEqual(convert.call_count, 2)

    def test_limits_and_errors(self):
        with patch.object(self.api, "get_text_neighbors") as lookup:
            self.assertEqual(self.post(" ").status_code, 400)
            self.assertEqual(self.post(b"\xff").status_code, 400)
            self.assertEqual(self.post("a" * 1_000_001).status_code, 413)
            self.assertEqual(self.post("data", "application/json").status_code, 415)
            self.assertEqual(self.client.get("/debug-sentry").status_code, 404)
            lookup.assert_not_called()
            lookup.side_effect = ValueError("private sample")
            with self.assertLogs(self.api.app.logger, level="ERROR") as logs:
                response = self.post("private sample")
            self.assertEqual(response.status_code, 500)
            self.assertNotIn("private sample", str(logs.output) + response.get_data(as_text=True))

    def test_origin_policy(self):
        for origin in ("https://example.org", self.api.app.config["CLIENT_ORIGIN"]):
            response = self.client.options("/text", headers={"Origin": origin})
            self.assertEqual(response.headers.get("Access-Control-Allow-Origin"),
                             None if origin == "https://example.org" else origin)
            self.assertNotIn("Access-Control-Allow-Credentials", response.headers)

    def test_doi_and_metadata(self):
        doi = "10.1101/833400"
        record = dict(doi=doi, title="Example", authors="A", date="2020-04-10", version="2")
        xml = b"<article><abstract><p>protein</p></abstract></article>"
        with patch.object(provider, "download", side_effect=[
            b'{"collection":[]}', json.dumps({"collection": [record]}), xml
        ]) as fetch:
            response = self.client.get("/doi/" + doi)
            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.json["xml_found"])
            self.assertEqual(response.json["paper_info"]["doi"], doi)
            self.assertIn("www.medrxiv.org", fetch.call_args.args[0])
            self.assertEqual(self.client.get("/doi/" + doi).json, response.json)
            self.assertEqual(fetch.call_count, 3)

    def test_arxiv_pdf(self):
        feed = b"""<feed xmlns="http://www.w3.org/2005/Atom"><entry>
        <title>Study</title><author><name>Author</name></author>
        <published>2020-01-10T00:00:00Z</published></entry></feed>"""
        with pymupdf.open() as document:
            document.new_page().insert_text((50, 50), "protein")
            pdf = document.tobytes()
        with patch.object(provider, "download", side_effect=[feed, pdf]):
            response = self.client.get("/doi/2001.12345")
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json["xml_found"])
        self.assertEqual(response.json["paper_neighbors"][0]["pmcid"], "PMC5")

    def test_provider_failures(self):
        with patch.object(provider.requests, "get") as get:
            self.assertEqual(self.client.get("/doi/unknown").status_code, 400)
            get.assert_not_called()
            get.side_effect = requests.Timeout()
            self.assertEqual(self.client.get("/doi/10.64898/2026.01.02.123456").status_code, 504)

    def test_bounded_download(self):
        response = MagicMock(status_code=200, is_redirect=False)
        response.__enter__.return_value = response
        response.iter_content.return_value = [b"ab", b"cd"]
        with patch.object(provider.requests, "get", return_value=response) as get:
            with self.assertRaises(BadGateway):
                provider.download("https://arxiv.org/pdf/2001.12345", {"arxiv.org"}, limit=3)
            self.assertFalse(get.call_args.kwargs["allow_redirects"])
            response.is_redirect = True
            response.headers = {"Location": "https://example.org/document"}
            with self.assertRaises(BadGateway):
                provider.download("https://arxiv.org/pdf/2001.12345", {"arxiv.org"})
            self.assertEqual(get.call_count, 2)

    def test_search_ranking_and_token_mean(self):
        query = self.words.text_to_vector("the protein cell protein unknown")
        expected = (self.vectors[5] * 2 + self.vectors[9]) / 3
        np.testing.assert_allclose(query[0], expected)
        distances = np.linalg.norm(self.vectors - query, axis=1)
        papers = self.search.get_paper_knn(query)
        self.assertEqual([p["pmcid"] for p in papers],
                         [f"PMC{i}" for i in np.argsort(distances)[:10]])
        np.testing.assert_allclose([p["distance"] for p in papers], np.sort(distances)[:10])

    def test_xml_unavailable_uses_published_pdf(self):
        doi = "10.1101/833400"
        record = dict(doi=doi, title="Example", authors="A", date="2020-04-10", version="2")

        def reply(status, data=b""):
            response = MagicMock(is_redirect=False, status_code=status)
            response.__enter__.return_value = response
            response.iter_content.return_value = [data]
            return response

        metadata = json.dumps({"collection": [record]}).encode()
        for unavailable in (reply(403), reply(404), reply(503), requests.Timeout()):
            with self.subTest(reason=unavailable), patch.object(
                provider.requests, "get", side_effect=[
                    reply(200, metadata), unavailable, reply(200, b"pdf")
                ]
            ) as get:
                content, _, xml = provider.get_doi_content(doi)
                self.assertFalse(xml)
                self.assertEqual(content, b"pdf")
                self.assertEqual(get.call_args.args[0],
                                 f"https://www.biorxiv.org/content/{doi}v2.full.pdf")
        with patch.object(provider.requests, "get",
                          side_effect=[reply(200, metadata), reply(429)]) as get:
            with self.assertRaises(BadGateway):
                provider.get_doi_content(doi)
            self.assertEqual(get.call_count, 2)

    def test_parser_bounds(self):
        from werkzeug.exceptions import UnprocessableEntity
        for data, xml in [(b"broken", True), (b"invalid", False), (b"%PDF-incomplete", False)]:
            with self.assertRaises(UnprocessableEntity):
                self.words.parse_content(data, xml)
        with self.assertRaises(UnprocessableEntity):
            self.words.bounded_text(["x" * 999999, "y"], " ")
        with patch.object(pymupdf, "open") as opened:
            opened.return_value.__enter__.return_value = SimpleNamespace(needs_pass=False, page_count=251)
            with self.assertRaises(UnprocessableEntity):
                self.words.parse_content(b"%PDF-test", False)

    def test_timeout_restores_alarm(self):
        import signal
        previous = signal.getsignal(signal.SIGALRM)
        with patch.object(self.search, "text_to_vector",
                          side_effect=lambda text: os.kill(os.getpid(), signal.SIGALRM)):
            response = self.post("protein")
        self.assertEqual(response.status_code, 504)
        self.assertEqual(signal.getsignal(signal.SIGALRM), previous)


if __name__ == "__main__":
    unittest.main()
