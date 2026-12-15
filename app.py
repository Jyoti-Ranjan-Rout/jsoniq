"""JSONIQ: Flask application and API routes.

Submitted JSON is processed in memory for the duration of the request and is
never written to disk, logged, or stored.
"""
import logging
import os

from flask import Flask, jsonify, render_template, request
from werkzeug.exceptions import HTTPException

from formatter import InvalidOptionError, format_json, minify_json
from validator import JSONIQError, validate_json

DEFAULT_MAX_BYTES = 5 * 1024 * 1024  # 5 MB
DEFAULT_GITHUB_URL = "https://github.com/Jyoti-Ranjan-Rout"

log = logging.getLogger("jsoniq")


class ApiError(Exception):
    def __init__(self, status, error_type, message):
        super().__init__(message)
        self.status, self.error_type, self.message = status, error_type, message


def _error_response(status, error_type, message):
    return jsonify(success=False, error={"type": error_type, "message": message}), status


def create_app(test_config=None):
    app = Flask(__name__, static_folder="public/static", static_url_path="/static")
    app.config["MAX_CONTENT_LENGTH"] = int(os.environ.get("JSONIQ_MAX_BYTES", DEFAULT_MAX_BYTES))
    app.config["GITHUB_URL"] = os.environ.get("JSONIQ_GITHUB_URL", DEFAULT_GITHUB_URL)
    if test_config:
        app.config.update(test_config)

    # ---- pages -----------------------------------------------------------
    @app.get("/")
    def index():
        return render_template(
            "index.html",
            github_url=app.config["GITHUB_URL"],
            max_bytes=app.config["MAX_CONTENT_LENGTH"],
        )

    # ---- API -------------------------------------------------------------
    def read_request():
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            raise ApiError(400, "BadRequest", 'Send a JSON body like {"json": "..."}.')
        text = data.get("json")
        if not isinstance(text, str):
            raise ApiError(400, "BadRequest", 'The "json" field must be a string.')
        if not text.strip():
            raise ApiError(400, "EmptyInput", "Input is empty. Paste some JSON or load the sample.")
        sort_keys = data.get("sort_keys", False)
        if not isinstance(sort_keys, bool):
            raise ApiError(400, "BadRequest", 'The "sort_keys" field must be true or false.')
        return text, data.get("indent", 2), sort_keys

    @app.post("/api/format")
    def api_format():
        text, indent, sort_keys = read_request()
        try:
            result = format_json(text, indent=indent, sort_keys=sort_keys)
        except InvalidOptionError as exc:
            raise ApiError(400, "InvalidOption", str(exc))
        except JSONIQError as exc:
            return jsonify(success=False, error=exc.payload), 422
        return jsonify(success=True, **result)

    @app.post("/api/minify")
    def api_minify():
        text, _indent, sort_keys = read_request()
        try:
            result = minify_json(text, sort_keys=sort_keys)
        except JSONIQError as exc:
            return jsonify(success=False, error=exc.payload), 422
        return jsonify(success=True, **result)

    @app.post("/api/validate")
    def api_validate():
        text, _indent, _sort = read_request()
        # The request itself succeeded even when the JSON is invalid, so: 200.
        return jsonify(success=True, **validate_json(text))

    # ---- errors ----------------------------------------------------------
    @app.errorhandler(ApiError)
    def handle_api_error(exc):
        return _error_response(exc.status, exc.error_type, exc.message)

    @app.errorhandler(413)
    def too_large(_exc):
        limit_mb = app.config["MAX_CONTENT_LENGTH"] / (1024 * 1024)
        return _error_response(413, "PayloadTooLarge", f"Input is too large. The limit is {limit_mb:g} MB.")

    @app.errorhandler(HTTPException)
    def handle_http_error(exc):
        if request.path.startswith("/api/"):
            return _error_response(exc.code, exc.name.replace(" ", ""), exc.description)
        return exc

    @app.errorhandler(Exception)
    def handle_unexpected(exc):
        log.exception("Unhandled error")  # never includes user input
        if request.path.startswith("/api/"):
            return _error_response(500, "ServerError", "Something went wrong on the server. Please try again.")
        return "Internal server error", 500

    # ---- headers ---------------------------------------------------------
    @app.after_request
    def security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; style-src 'self' https://fonts.googleapis.com; "
            "font-src https://fonts.gstatic.com; img-src 'self' data:; "
            "base-uri 'none'; form-action 'self'; frame-ancestors 'none'",
        )
        if request.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", 5000)),
            debug=os.environ.get("FLASK_DEBUG") == "1")
