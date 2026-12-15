"""Build and check a complete, immutable PSS data release."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from artifacts import SearchIndex, WordVectors
from find_coordinates import get_coordinates

FILES = ("journals.tsv", "papers.npy", "pmc.npy", "words.npy", "words.json", "plot.json")


def manifest(directory):
    lines = []
    for name in FILES:
        path = directory / name
        if path.is_symlink() or not path.is_file() or not path.stat().st_size:
            raise ValueError(f"Expected a regular nonempty file for {name}")
        with path.open("rb") as source:
            digest = hashlib.file_digest(source, "sha256").hexdigest()
        lines.append(f"{digest}  {name}\n")
    return "".join(lines)


def verify(directory, approved):
    # The service account must have read-only access to both inputs.
    if manifest(directory) != approved.read_text(encoding="ascii"):
        raise ValueError("Unapproved or incomplete release")
    index = SearchIndex(directory)
    words = WordVectors(directory)
    for vectors in (index.papers, words.values):
        for i in range(0, len(vectors), 32768):
            if not np.isfinite(vectors[i:i + 32768]).all():
                raise ValueError("Invalid vectors")
    with (directory / "plot.json").open() as source:
        plot = json.load(source)
    if not plot or not isinstance(plot, list):
        raise ValueError("Invalid plot")
    coords = get_coordinates(index.papers[:1])
    if not np.isfinite(list(coords.values())).all():
        raise ValueError("Invalid encoder output")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["manifest", "verify"])
    parser.add_argument("data", type=Path)
    parser.add_argument("approval", type=Path, nargs="?")
    args = parser.parse_args()
    if args.action == "manifest":
        print(manifest(args.data), end="")
    elif args.approval:
        verify(args.data, args.approval)
    else:
        parser.error("verify requires a separately approved manifest")
