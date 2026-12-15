from functools import lru_cache

import lxml.etree as ET
import numpy as np
import pymupdf
import spacy
from flask import abort

from artifacts import WordVectors
from settings import DATA_DIR


@lru_cache(maxsize=1)
def models():
    return spacy.load("en_core_web_sm", disable=["parser", "ner"]), WordVectors(DATA_DIR)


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
    if not text.strip() or len(text) > 1_000_000:
        abort(422)
    nlp, words = models()
    total = np.zeros(words.vector_size)
    count = 0
    # Discard temporary vocabulary and string-store entries after this request.
    with nlp.memory_zone():
        for token in nlp(text):
            lemma = token.lemma_
            if lemma in words and lemma not in nlp.Defaults.stop_words:
                total += words[lemma]
                count += 1
    if not count:
        abort(400)
    return (total / count)[np.newaxis, :]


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
