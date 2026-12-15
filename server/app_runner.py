"""Search API. Keep user text out of shared caches and error reports."""
import os

from flask import Flask, abort, jsonify, request
from werkzeug.exceptions import HTTPException

from document_downloader import normalize_identifier

app = Flask(__name__)
app.config.update(
    MAX_CONTENT_LENGTH=1_000_000,
    CLIENT_ORIGIN=os.environ.get("PSS_CLIENT_ORIGIN", "https://greenelab.github.io"),
)


@app.after_request
def protect_response(response):
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.vary.add("Origin")
    if request.origin and request.origin == app.config["CLIENT_ORIGIN"]:
        response.headers["Access-Control-Allow-Origin"] = request.origin
        response.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
        response.headers["Access-Control-Allow-Headers"] = "Content-Type"
    return response


@app.errorhandler(HTTPException)
def client_error(error):
    response = error.get_response()
    response.data = jsonify(message=error.name).data
    response.content_type = "application/json"
    return response


@app.errorhandler(Exception)
def internal_error(error):
    # Some library exceptions contain the input. Only record the exception class.
    app.logger.error("Search failed (%s)", type(error).__name__)
    return jsonify(message="Search unavailable"), 500


@app.get("/")
def index():
    return "Hello from API server\n"


@app.get("/doi/<path:user_doi>")
def recommendation(user_doi):
    identifier = normalize_identifier(user_doi)
    from find_knn import get_doi_neighbors
    return get_doi_neighbors(identifier)


@app.post("/text")
def text_parser():
    if request.mimetype != "text/plain" or request.content_encoding:
        abort(415)
    try:
        text = request.get_data(cache=False).decode("utf-8")
    except UnicodeDecodeError:
        abort(400)
    if not text.strip():
        abort(400)
    from find_knn import get_text_neighbors
    return get_text_neighbors(text)


if __name__ == "__main__":
    app.run()
