"""Offline regression tests. Neither cloud credentials nor production data required."""
import json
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

import document_downloader as provider
import find_knn
import word_vectors
from app_runner import app
from artifacts import FEATURES, SearchIndex, export_papers, export_words, nearest
from find_coordinates import get_coordinates
from release import manifest, verify


class SearchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.data = Path(temp.name)
        for module in (find_knn, word_vectors):
            change = patch.object(module, "DATA_DIR", cls.data)
            change.start()
            cls.addClassCleanup(change.stop)
        for function in (find_knn.index, word_vectors.models, find_knn.get_doi_neighbors):
            function.cache_clear()
            cls.addClassCleanup(function.cache_clear)
        cls.vectors = np.random.default_rng(17).normal(size=(20, 300))
        frame = pd.DataFrame(cls.vectors, columns=FEATURES)
        frame.insert(0, "document", [f"PMC{i}" for i in range(20)])
        frame.insert(0, "journal", [f"Journal{i}" for i in range(20)])
        source = cls.data / "journals.tsv"
        frame.to_csv(source, sep="\t", index=False)
        export_papers(source, cls.data)
        model = SimpleNamespace(index_to_key=["protein"], vectors=cls.vectors[5:6])
        export_words(model, cls.data)
        cls.client = app.test_client()

    def post(self, data, media="text/plain", **kwargs):
        return self.client.post("/text", data=data, content_type=media, **kwargs)

    def test_text_is_recomputed_and_never_echoed(self):
        with patch.object(find_knn, "text_to_vector", wraps=word_vectors.text_to_vector) as convert:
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
        with patch.object(find_knn, "get_text_neighbors") as lookup:
            self.assertEqual(self.post(" ").status_code, 400)
            self.assertEqual(self.post(b"\xff").status_code, 400)
            self.assertEqual(self.post("a" * 1_000_001).status_code, 413)
            self.assertEqual(self.post("data", "application/json").status_code, 415)
            self.assertEqual(self.client.get("/debug-sentry").status_code, 404)
            lookup.assert_not_called()
            lookup.side_effect = ValueError("private sample")
            with self.assertLogs(app.logger, level="ERROR") as logs:
                response = self.post("private sample")
            self.assertEqual(response.status_code, 500)
            self.assertNotIn("private sample", str(logs.output) + response.text)

    def test_origin_policy(self):
        for origin in ("https://example.org", app.config["CLIENT_ORIGIN"]):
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

    def test_exact_distances_across_blocks(self):
        query = self.vectors[9:10]
        distances = np.linalg.norm(self.vectors - query, axis=1)
        actual = nearest(query, self.vectors, block_size=3)
        self.assertEqual([i for _, i in actual], list(np.argsort(distances)[:10]))
        np.testing.assert_allclose([d for d, _ in actual], np.sort(distances)[:10])
        self.assertTrue(np.isfinite(list(get_coordinates(query).values())).all())

    def test_release_integrity(self):
        plot = self.data / "plot.json"
        plot.write_text('[{"x": 1}]')
        approved = self.data / "SHA256SUMS"
        approved.write_text(manifest(self.data))
        verify(self.data, approved)
        plot.write_text('[{"x": 2}]')
        with self.assertRaises(ValueError):
            verify(self.data, approved)
        plot.unlink()
        with self.assertRaises(ValueError):
            verify(self.data, approved)

    def test_reject_mismatched_data(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            np.save(root / "papers.npy", self.vectors)
            np.save(root / "pmc.npy", ["PMC1"])
            with self.assertRaises(ValueError):
                SearchIndex(root)


if __name__ == "__main__":
    unittest.main()
