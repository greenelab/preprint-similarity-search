"""Search the public corpus. Only public identifier results can be cached."""
from functools import lru_cache

from cachetools.func import ttl_cache

from artifacts import SearchIndex, nearest
from document_downloader import get_doi_content
from find_coordinates import get_coordinates
from settings import CACHE_TTL_SECS, CACHE_MAX_SIZE, DATA_DIR
from word_vectors import parse_content, text_to_vector


@lru_cache(maxsize=1)
def index():
    return SearchIndex(DATA_DIR)


def get_paper_knn(query_vec):
    model = index()
    return [
        {"distance": distance, "pmcid": str(model.ids[row])}
        for distance, row in nearest(query_vec, model.papers)
    ]


def get_journal_knn(query_vec):
    model = index()
    return [
        {"distance": round(distance, 3), "document": str(model.documents[row])}
        for distance, row in nearest(query_vec, model.journals)
    ]


def search(vector):
    return {
        "paper_neighbors": get_paper_knn(vector),
        "journal_neighbors": get_journal_knn(vector),
        "coordinates": get_coordinates(vector),
    }


@ttl_cache(ttl=CACHE_TTL_SECS, maxsize=CACHE_MAX_SIZE)
def get_doi_neighbors(identifier):
    content, metadata, xml_found = get_doi_content(identifier)
    result = search(parse_content(content, is_xml=xml_found))
    return dict(result, paper_info=metadata, xml_found=xml_found)


def get_text_neighbors(user_text):
    return search(text_to_vector(user_text))
