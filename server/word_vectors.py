import pickle

import lxml.etree as ET
import numpy as np
import spacy
import pymupdf

from flask import abort

disabled_pipelines = ["parser", "ner"]
nlp = spacy.load("en_core_web_sm", disable=disabled_pipelines)
stop_words = nlp.Defaults.stop_words

with open("data/word_model.wv.pkl", "rb") as wv_fh:
    word_model_wv = pickle.load(wv_fh)

filter_tag_list = [
    "sc",
    "italic",
    "xref",
    "label",
    "sub",
    "sup",
    "inline-formula",
    "fig",
    "disp-formula",
    "bold",
    "table-wrap",
    "table",
    "thead",
    "tbody",
    "caption",
    "tr",
    "td",
]


def text_to_vector(text):
    """
    Parses input plain text and returns a numpy vector based on the
    pre-loaded `word_model_wv`.

    Args:
      * text: plain text string
    """

    if len(text) > 1_000_000:
        abort(422)

    tokens = list(
        map(
            lambda x: x.lemma_,
            filter(
                lambda tok: tok.lemma_ in word_model_wv
                and tok.lemma_ not in stop_words,
                nlp(text),
            ),
        )
    )

    num_tokens = len(tokens)
    # Generate error message if no valid tokens are found
    if num_tokens == 0:
        abort(400)

    # Calculate the mean of all token vectors and convert it to a vector
    # whose shape is accepted by KNN search function.
    vec = np.zeros(word_model_wv.vector_size)
    for tok in tokens:
        vec += word_model_wv[tok]
    vec = (vec / num_tokens)[np.newaxis, :]

    return vec


def parse_content(content, is_xml=True):
    if is_xml:
        parser = ET.XMLParser(resolve_entities=False, no_network=True, load_dtd=False)
        try:
            root = ET.fromstring(content, parser)
        except ET.XMLSyntaxError:
            abort(422)
        ET.strip_tags(root, *filter_tag_list)
        nodes = root.xpath("//abstract/p|//abstract/title|//body/sec//p|//body/sec//title")
        pieces = ("".join(node.itertext()) for node in nodes)
        text = bounded_text(pieces, " ")
    else:
        if not content.startswith(b"%PDF-"):
            abort(422)
        try:
            with pymupdf.open(stream=content, filetype="pdf") as document:
                if document.needs_pass or document.page_count > 250:
                    abort(422)
                text = bounded_text((page.get_text() for page in document), "")
        except (pymupdf.FileDataError, RuntimeError, ValueError):
            abort(422)
    return text_to_vector(text)


def bounded_text(pieces, separator):
    length = 0
    chunks = []
    for piece in pieces:
        length += len(piece) + (len(separator) if chunks else 0)
        if length > 1_000_000:
            abort(422)
        chunks.append(piece)
    return separator.join(chunks)
