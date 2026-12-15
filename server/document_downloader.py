"""Download bounded documents from the supported preprint providers."""
from datetime import date
import json
import re
from urllib.parse import urljoin, urlsplit

from flask import abort
from lxml import etree as ET
import requests

DOI = re.compile(r"10\.(?:1101|64898)/(?:\d{4}\.\d{2}\.\d{2}\.)?\d{4,10}", re.ASCII)
ARXIV = re.compile(r"(?:\d{4}\.\d{4,5}|[a-zA-Z.-]{2,32}/\d{7})(?:v[1-9]\d{0,2})?", re.ASCII)
METADATA_LIMIT = 1_000_000
DOCUMENT_LIMIT = 25_000_000


def normalize_identifier(value):
    if len(value) <= 64:
        doi = re.sub(r"v[1-9][0-9]{0,2}$", "", value)
        if DOI.fullmatch(doi):
            return doi
        if ARXIV.fullmatch(value):
            return value
    abort(400)


def download(url, hosts, limit=DOCUMENT_LIMIT, *, optional_xml=False):
    """Only follow redirects to the provider selected by the caller."""
    for _ in range(4):
        parts = urlsplit(url)
        if parts.scheme != "https" or parts.netloc not in hosts:
            abort(502)
        with requests.get(url, stream=True, timeout=(5, 20), allow_redirects=False) as response:
            if response.is_redirect:
                url = urljoin(url, response.headers["Location"])
                continue
            if response.status_code == 404 or (
                optional_xml and (response.status_code == 403 or response.status_code >= 500)
            ):
                return None
            if response.status_code != 200:
                abort(502)
            data = bytearray()
            for chunk in response.iter_content(64 * 1024):
                if len(data) + len(chunk) > limit:
                    abort(502)
                data.extend(chunk)
            return bytes(data)
    abort(502)


def get_doi_content(identifier):
    identifier = normalize_identifier(identifier)
    try:
        if ARXIV.fullmatch(identifier):
            return arxiv(identifier)
        return rxiv(identifier)
    except requests.Timeout:
        abort(504)
    except (requests.RequestException, ValueError, KeyError, TypeError,
            AttributeError, IndexError, ET.XMLSyntaxError):
        abort(502)


def rxiv(doi):
    for provider in ("biorxiv", "medrxiv"):
        raw = download(f"https://api.biorxiv.org/details/{provider}/{doi}",
                       {"api.biorxiv.org"}, METADATA_LIMIT)
        if not raw:
            continue
        papers = json.loads(raw)["collection"]
        if not papers:
            continue
        paper = papers[-1]
        if paper["doi"] != doi or not re.fullmatch(r"[1-9][0-9]{0,2}", str(paper["version"])):
            abort(502)
        metadata = dict(title=paper["title"], authors=paper["authors"], doi=doi,
                        accepted_date=paper["date"], publisher="Cold Spring Harbor Laboratory")
        hosts = {f"www.{provider}.org", f"{provider}.org"}
        base = f"https://www.{provider}.org/content"
        day = date.fromisoformat(paper["date"]).strftime("%Y/%m/%d")
        # XML is optional. Keep the provider's public PDF fallback, without
        # swallowing redirect policy, rate limit or document size errors.
        try:
            xml = download(f"{base}/early/{day}/{doi.split('/')[1]}.source.xml",
                           hosts, optional_xml=True)
        except (requests.ConnectionError, requests.Timeout):
            xml = None
        if xml and xml.lstrip().startswith((b"<?xml", b"<article", b"<!DOCTYPE article")):
            return xml, metadata, True
        pdf = download(f"{base}/{doi}v{paper['version']}.full.pdf", hosts)
        if not pdf:
            abort(404)
        return pdf, metadata, False
    abort(404)


def arxiv(identifier):
    hosts = {"export.arxiv.org", "arxiv.org"}
    raw = download(f"https://export.arxiv.org/api/query?id_list={identifier}",
                   hosts, METADATA_LIMIT)
    if not raw:
        abort(404)
    parser = ET.XMLParser(resolve_entities=False, load_dtd=False, no_network=True)
    entry = ET.fromstring(raw, parser).find("{*}entry")
    if entry is None or entry.findtext("{*}title") == "Error":
        abort(404)
    metadata = dict(
        title=entry.findtext("{*}title").replace("\n", " "),
        authors="; ".join(node.text for node in entry.findall("{*}author/{*}name")),
        accepted_date=entry.findtext("{*}published")[:10],
        doi=identifier, publisher="arXiv - Cornell University",
    )
    pdf = download(f"https://arxiv.org/pdf/{identifier}", hosts)
    if not pdf:
        abort(404)
    return pdf, metadata, False
