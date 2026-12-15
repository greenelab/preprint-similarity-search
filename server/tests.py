#!/usr/bin/env python3

"""
Check a candidate paper index against its original source rows.

Requires an input `embeddings_filename` argument, which should include
embeddings of papers that are already in the backend's paper index.

The first and last data rows of the input file will be read into memory
(with slight changes by rounding), and converted into numpy vectors,
whose closest neighbors will then be searched in the paper index.

In both cases, the closest neighbor should be the input paper itself.

Use PSS_DATA_DIR to select a staged dataset.
"""

import os
import sys

import numpy as np


def get_first_row():
    """Get the first data row in paper embeddings file."""

    with open(embeddings_filename, 'r') as fh:
        fh.readline() # skip the header line
        first_row = fh.readline()

    return first_row


def get_last_row():
    """Get the last data row in paper embeddings file."""

    with open(embeddings_filename, 'rb') as fh:
        fh.seek(-2, os.SEEK_END)
        while fh.read(1) != b'\n':
            fh.seek(-2, os.SEEK_CUR)

        last_row = fh.readline().decode()

    return last_row


def get_np_vec(data_row):
    """Convert an input data row into a numpy vector."""

    tokens = data_row.strip().split('\t')
    pmc = tokens[1]

    # Use round() to avoid exact match
    vec = [round(float(x), 3) for x in tokens[-300:]]

    # Convert Python list to NumPy array, which is expected by get_paper_knn()
    np_vec = np.array(vec).reshape(1, -1)

    return (pmc, np_vec)


def test_paper_knn(data_row):
    """Confirm the closest neighbor of an input data row."""

    pmc, np_vec = get_np_vec(data_row)
    distance, row = nearest(np_vec, model.papers, count=1)[0]
    closest = {"pmcid": model.ids[row], "distance": distance}

    print(
        f"Closest neighbor: {closest['pmcid']}; distance: {closest['distance']}"
    )

    if closest['pmcid'] != pmc or closest['distance'] >= 1e-2:
        raise ValueError("Release does not match the supplied embedding rows")
    print(f"{pmc} confirmed\n")


# Test harness
if __name__ == "__main__":
    # Enforce correct usage:
    if len(sys.argv) != 2:
        print(f"Usage: ./tests.py [paper_embeddings_filename]", flush=True)
        sys.exit(1)

    embeddings_filename = sys.argv[1]

    # Import server modules
    from artifacts import SearchIndex, nearest
    from settings import DATA_DIR
    model = SearchIndex(DATA_DIR)

    # Test first paper
    first_row = get_first_row()
    test_paper_knn(first_row)

    # Test last paper
    last_row = get_last_row()
    test_paper_knn(last_row)
