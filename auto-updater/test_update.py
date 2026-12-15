"""Smoke-test the offline release path with synthetic, local data only."""
from io import BytesIO
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

import numpy as np
import pandas as pd

from downloader import staged_archives
from journal_centroid import generate_journal_centroid
from paper_parser import process_tarball
from saucie_coordinates import generate_saucie_coordinates
from artifacts import export_papers, export_words


class CandidateTests(unittest.TestCase):
    def test_local_candidate(self):
        with TemporaryDirectory() as tmp:
            data = Path(tmp)
            vectors = np.random.default_rng(23).normal(size=(2, 300))
            export_words(SimpleNamespace(index_to_key=["protein", "gene"], vectors=vectors), data)
            archive = data / "example.xml.tar.gz"
            with tarfile.open(archive, "w:gz") as output:
                for i, token in enumerate((b"protein ", b"gene ")):
                    content = (b'<article article-type="research-article"><body><p>'
                               + token * 32 + b"</p></body></article>")
                    info = tarfile.TarInfo(f"Journal{i}/PMC{i}.xml")
                    info.size = len(content)
                    output.addfile(info, BytesIO(content))
            os.environ["PSS_PMC_ARCHIVES"] = str(data)
            self.assertEqual(staged_archives(), data.resolve())
            old = data / "previous.tsv"
            old.write_text("file_path\nJournal/PMC9.xml\n")
            source = data / "embeddings.tsv"
            process_tarball(archive, old, data, data / "pmc.tsv", source, data / "counts.tsv")
            generate_journal_centroid(source, data / "journals.tsv")
            export_papers(source, data)
            script = Path(__file__).resolve().parents[1] / "server" / "tests.py"
            subprocess.run([sys.executable, script, source], check=True,
                           env=dict(os.environ, PSS_DATA_DIR=str(data)))
            if not shutil.which("Rscript"):
                self.skipTest("Rscript needed for map binning")
            old_map = data / "old.tsv"
            old_map.write_text("dim1\tdim2\tjournal\tdocument\n1.3\t2.1\tJournal\tPMC9\n")
            mapped = data / "mapped.tsv"
            generate_saucie_coordinates(source, old_map, mapped, data / "plot.json")
            self.assertEqual(set(pd.read_csv(mapped, sep="\t").document), {"PMC0", "PMC1", "PMC9"})
