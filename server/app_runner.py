"""Search API. Keep user text out of shared caches and error reports."""
import os

from flask import Flask, abort, jsonify, request
from werkzeug.exceptions import HTTPException

from document_downloader import normalize_identifier
from find_knn import get_doi_neighbors, get_text_neighbors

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
    origin = request.headers.get("Origin")
    if origin and origin == app.config["CLIENT_ORIGIN"]:
        response.headers["Access-Control-Allow-Origin"] = origin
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


@app.route("/")
def index():
    return "Hello from API server\n"


@app.route("/doi/<path:user_doi>")
def recommendation(user_doi):
    identifier = normalize_identifier(user_doi)
    return get_doi_neighbors(identifier)


@app.route("/text", methods=["POST"])
def text_parser():
    if request.mimetype not in ("", "text/plain") or request.headers.get("Content-Encoding"):
        abort(415)
    limit = app.config["MAX_CONTENT_LENGTH"]
    if request.content_length is not None and request.content_length > limit:
        abort(413)
    body = request.stream.read(limit + 1)
    if len(body) > limit:
        abort(413)
    try:
        text = body.decode("utf-8")
    except UnicodeDecodeError:
        abort(400)
    if not text.strip():
        abort(400)
    return get_text_neighbors(text)


if __name__ == "__main__":
    app.run(threaded=False)
