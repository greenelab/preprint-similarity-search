"""Data-only interchange between the offline updater and the serving process."""
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.spatial.distance import cdist

FEATURES = [f"feat_{i}" for i in range(300)]


class WordVectors:
    vector_size = 300

    def __init__(self, directory):
        directory = Path(directory)
        self.values = np.load(directory / "words.npy", mmap_mode="r", allow_pickle=False)
        with (directory / "words.json").open(encoding="utf-8") as stream:
            words = json.load(stream)
        if not isinstance(words, list) or not all(isinstance(w, str) for w in words):
            raise ValueError("Invalid vocabulary")
        self.rows = {word: i for i, word in enumerate(words)}
        if (self.values.shape != (len(self.rows), self.vector_size)
                or self.values.dtype not in (np.float32, np.float64) or not words):
            raise ValueError("Inconsistent word vectors")

    def __contains__(self, word):
        return word in self.rows

    def __getitem__(self, word):
        return self.values[self.rows[word]]


def export_words(model, destination):
    """Pass an already loaded, trusted KeyedVectors object in the offline build."""
    words = model.index_to_key if hasattr(model, "index_to_key") else model.index2word
    destination = Path(destination)
    if model.vectors.shape != (len(words), 300) or not np.isfinite(model.vectors).all():
        raise ValueError("Invalid source vectors")
    np.save(destination / "words.npy", model.vectors, allow_pickle=False)
    (destination / "words.json").write_text(json.dumps(words), encoding="utf-8")


def export_papers(filename, destination):
    destination = Path(destination)
    frame = pd.read_csv(filename, sep="\t", usecols=["document", *FEATURES])
    if frame.empty or frame.document.isna().any():
        raise ValueError("Missing paper identifiers")
    vectors = np.ascontiguousarray(frame[FEATURES], dtype=np.float64)
    if not np.isfinite(vectors).all():
        raise ValueError("Non-finite embeddings")
    np.save(destination / "papers.npy", vectors, allow_pickle=False)
    np.save(destination / "pmc.npy", np.asarray(frame.document, dtype=str), allow_pickle=False)


class SearchIndex:
    """Compute exact Euclidean neighbors in blocks over read-only rows."""

    def __init__(self, directory):
        directory = Path(directory)
        self.papers = np.load(directory / "papers.npy", mmap_mode="r", allow_pickle=False)
        self.ids = np.load(directory / "pmc.npy", mmap_mode="r", allow_pickle=False)
        if (self.ids.ndim != 1 or self.ids.dtype.kind != "U" or not len(self.ids)
                or self.papers.shape != (len(self.ids), 300) or self.papers.dtype != np.float64):
            raise ValueError("Inconsistent paper index")
        journals = pd.read_csv(directory / "journals.tsv", sep="\t")
        self.documents = journals.document.to_numpy(dtype=str)
        self.journals = journals[FEATURES].to_numpy(dtype=np.float64)
        if not len(journals) or not np.isfinite(self.journals).all():
            raise ValueError("Invalid journal index")


def nearest(query, vectors, count=10, block_size=32768):
    if query.shape != (1, 300) or not np.isfinite(query).all():
        raise ValueError("Invalid query vector")
    best = []
    for start in range(0, len(vectors), block_size):
        block = vectors[start:start + block_size]
        distances = cdist(query, block, metric="euclidean")[0]
        if not np.isfinite(distances).all():
            raise ValueError("Invalid embedding distance")
        # Sort ties by row so the result is independent of the block size.
        rows = np.argsort(distances, kind="stable")[:count]
        best.extend((float(distances[i]), start + int(i)) for i in rows)
        best = sorted(best)[:count]
    return best
