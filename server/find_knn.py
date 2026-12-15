"""Get K nearest neighbors from KNN models."""

import cachetools.func
from settings import CACHE_TTL_SECS, CACHE_MAX_SIZE
import numpy as np

from document_downloader import get_doi_content
from find_coordinates import get_coordinates
from utils import (
    get_journal_model, get_paper_model, get_pmc_map,
    timeout
)
from word_vectors import parse_content, text_to_vector

N_NEIGHBORS = 10  # number of closest neighbors to find

# Build journal_model
journal_df, journal_model = get_journal_model(N_NEIGHBORS)

# Build paper_model
paper_model = get_paper_model(N_NEIGHBORS)

# Build paper PMC map
pmc_map = get_pmc_map()


@timeout(seconds=240)
@cachetools.func.ttl_cache(ttl=CACHE_TTL_SECS, maxsize=CACHE_MAX_SIZE)
def get_doi_neighbors(user_doi):
    """
    Find the closest papers and journals given an input paper's DOI.
    Arguments:
      * user_doi: biorxiv DOI
    """

    content, paper_metadata, xml_found = get_doi_content(user_doi)
    query_vec = parse_content(content, is_xml=xml_found)

    paper_knn = get_paper_knn(query_vec)
    journal_knn = get_journal_knn(query_vec)
    coordinates = get_coordinates(query_vec)

    return {
        "paper_neighbors": paper_knn,
        "journal_neighbors": journal_knn,
        "coordinates": coordinates,
        "paper_info": paper_metadata,
        "xml_found": xml_found
    }


@timeout(seconds=240)
def get_text_neighbors(user_text):
    """
    Find the closest papers and journals given an input plain text.
    Arguments:
      * user_text: user's input plain text
    """

    query_vec = text_to_vector(user_text)

    paper_knn = get_paper_knn(query_vec)
    journal_knn = get_journal_knn(query_vec)
    coordinates = get_coordinates(query_vec)

    return {
        "paper_neighbors": paper_knn,
        "journal_neighbors": journal_knn,
        "coordinates": coordinates,
    }


def get_journal_knn(query_vec):
    """Find the K nearest journals."""

    top_journals = journal_model.kneighbors_graph(query_vec, mode="distance")
    matched_rows = list(top_journals.indices)
    journal_data = list(
        zip(
            top_journals.data,
            journal_df.reset_index().document[matched_rows].tolist(),
        )
    )

    journal_knn = [
        dict(
            distance=np.round(data_row[0], 3),
            document=data_row[1],
        )
        for data_row in journal_data
    ]

    return journal_knn


def get_paper_knn(query_vec):
    """Find the K nearest papers."""

    top_papers = paper_model.kneighbors_graph(query_vec, mode="distance")
    matched_rows = list(top_papers.indices)
    distances = list(top_papers.data)

    paper_knn = list()
    for idx, row in enumerate(matched_rows):
        node = {
            "distance": distances[idx],
            "pmcid": pmc_map[row],
        }
        paper_knn.append(node)

    return paper_knn
