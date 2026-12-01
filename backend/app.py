"""Aplikacja Flask: API w formacie JSON pod /api oraz serwowanie frontendu.

Opis punktów końcowych i formatu odpowiedzi: docs/api.md.
"""

from __future__ import annotations

import mimetypes
import threading
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory
from werkzeug.exceptions import HTTPException
from werkzeug.utils import secure_filename

from . import config
from .data_loader import DatasetError, find_dataset, list_datasets, load_documents
from .pipeline import (
    ParamsError,
    PipelineParams,
    ProcessedData,
    process_dataset,
    summarize,
    top_terms_for_document,
)
from .vectorizer import VectorizationError

# W rejestrze Windows typ .js bywa ustawiony na text/plain, a wtedy przeglądarka
# odmawia wczytania modułów JavaScript.
mimetypes.add_type("application/javascript", ".js")
mimetypes.add_type("text/css", ".css")

SNIPPET_LENGTH = 280
MAX_PER_PAGE = 100


class ApiError(Exception):
    """Błąd zwracany klientowi jako JSON: {"error": {"code": ..., "message": ...}}."""

    def __init__(self, status: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


class DataStore:
    """Przechowuje w pamięci ostatnio przetworzony zbiór (wspólny dla wszystkich widoków)."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._active: ProcessedData | None = None

    def set(self, data: ProcessedData) -> None:
        with self._lock:
            self._active = data

    def get(self) -> ProcessedData | None:
        with self._lock:
            return self._active

    def require(self) -> ProcessedData:
        data = self.get()
        if data is None:
            raise ApiError(
                404, "no_active_dataset",
                "Żaden zbiór nie został jeszcze przetworzony. Wybierz zbiór danych.",
            )
        return data


def create_app(
    data_dir: Path | None = None,
    upload_dir: Path | None = None,
) -> Flask:
    """Tworzy aplikację; katalogi można podmienić w testach."""
    data_dir = Path(data_dir or config.DATA_DIR)
    upload_dir = Path(upload_dir or config.UPLOAD_DIR)

    app = Flask(__name__, static_folder=str(config.FRONTEND_DIR), static_url_path="")
    app.config["MAX_CONTENT_LENGTH"] = config.MAX_UPLOAD_BYTES
    app.json.ensure_ascii = False
    store = DataStore()
    app.extensions["data_store"] = store

    # ------------------------------------------------------------------ błędy

    @app.errorhandler(ApiError)
    def handle_api_error(error: ApiError):
        return jsonify(error={"code": error.code, "message": error.message}), error.status

    @app.errorhandler(HTTPException)
    def handle_http_error(error: HTTPException):
        if not request.path.startswith("/api/"):
            return error
        messages = {
            404: "Nie znaleziono zasobu.",
            405: "Metoda niedozwolona dla tego adresu.",
            413: f"Plik jest za duży (limit {config.MAX_UPLOAD_BYTES // (1024 * 1024)} MB).",
        }
        message = messages.get(error.code, error.description)
        return jsonify(error={"code": error.name.lower().replace(" ", "_"), "message": message}), error.code

    @app.errorhandler(Exception)
    def handle_unexpected_error(error: Exception):
        app.logger.exception("Nieobsłużony błąd")
        if not request.path.startswith("/api/"):
            return "Błąd serwera", 500
        return jsonify(error={"code": "internal_error", "message": "Wewnętrzny błąd serwera."}), 500

    # --------------------------------------------------------------- frontend

    @app.get("/")
    def index():
        return send_from_directory(config.FRONTEND_DIR, "index.html")

    # -------------------------------------------------------------------- API

    @app.get("/api/health")
    def health():
        return jsonify(status="ok")

    @app.get("/api/datasets")
    def get_datasets():
        active = store.get()
        return jsonify(
            datasets=[info.to_dict() for info in list_datasets(data_dir, upload_dir)],
            active=active.dataset_id if active else None,
            default=config.DEFAULT_DATASET,
            defaults=PipelineParams().to_dict(),
        )

    @app.post("/api/datasets")
    def upload_dataset():
        file = request.files.get("file")
        if file is None or not file.filename:
            raise ApiError(400, "missing_file", "Nie przesłano pliku (pole formularza „file”).")

        filename = secure_filename(file.filename)
        suffix = Path(filename).suffix.lower()
        if not filename or suffix not in config.ALLOWED_EXTENSIONS:
            raise ApiError(400, "unsupported_format", "Dozwolone są tylko pliki CSV i JSON.")

        taken = {info.id for info in list_datasets(data_dir, upload_dir)}
        stem, candidate, counter = Path(filename).stem, filename, 2
        while candidate in taken:
            candidate = f"{stem}-{counter}{suffix}"
            counter += 1

        upload_dir.mkdir(parents=True, exist_ok=True)
        target = upload_dir / candidate
        file.save(target)
        try:
            documents = load_documents(target)
        except DatasetError as exc:
            target.unlink(missing_ok=True)
            raise ApiError(400, "invalid_dataset", str(exc)) from exc

        info = find_dataset(candidate, data_dir, upload_dir)
        return jsonify(dataset={**info.to_dict(), "n_documents": len(documents)}), 201

    @app.post("/api/datasets/<dataset_id>/process")
    def process(dataset_id: str):
        try:
            info = find_dataset(dataset_id, data_dir, upload_dir)
        except DatasetError as exc:
            raise ApiError(404, "dataset_not_found", str(exc)) from exc

        body = request.get_json(silent=True)
        if body is None and request.get_data(as_text=True).strip():
            raise ApiError(400, "invalid_json", "Treść żądania nie jest poprawnym JSON-em.")
        try:
            params = PipelineParams.from_dict(body)
        except ParamsError as exc:
            raise ApiError(400, "invalid_params", str(exc)) from exc

        try:
            data = process_dataset(info.path, params)
        except DatasetError as exc:
            raise ApiError(400, "invalid_dataset", str(exc)) from exc
        except VectorizationError as exc:
            raise ApiError(422, "vectorization_failed", str(exc)) from exc

        store.set(data)
        return jsonify(summary=summarize(data))

    @app.get("/api/summary")
    def get_summary():
        return jsonify(summary=summarize(store.require()))

    @app.get("/api/documents")
    def get_documents():
        data = store.require()
        page = _int_arg("page", 1, minimum=1)
        per_page = _int_arg("per_page", 20, minimum=1, maximum=MAX_PER_PAGE)
        query = request.args.get("q", "").strip().lower()
        category = request.args.get("category", "").strip()

        documents = data.documents
        if category:
            documents = documents[documents["category"] == category]
        if query:
            haystack = documents["title"].str.lower() + "\n" + documents["text"].str.lower()
            documents = documents[haystack.str.contains(query, regex=False)]

        total = len(documents)
        rows = documents.iloc[(page - 1) * per_page : page * per_page]
        return jsonify(
            documents=[
                {
                    "id": row.id,
                    "title": row.title,
                    "category": row.category,
                    "snippet": _snippet(row.text),
                    "clean_snippet": _snippet(row.clean_text),
                    "n_words": int(row.n_words),
                    "n_tokens": int(row.n_tokens),
                }
                for row in rows.itertuples()
            ],
            page=page,
            per_page=per_page,
            total=total,
            pages=max((total + per_page - 1) // per_page, 1),
        )

    @app.get("/api/documents/<doc_id>")
    def get_document(doc_id: str):
        data = store.require()
        matches = data.documents.index[data.documents["id"] == doc_id]
        if len(matches) == 0:
            raise ApiError(404, "document_not_found", f"Nie znaleziono dokumentu „{doc_id}”.")
        position = int(matches[0])
        row = data.documents.iloc[position]
        return jsonify(
            document={
                "id": row["id"],
                "title": row["title"],
                "category": row["category"],
                "text": row["text"],
                "clean_text": row["clean_text"],
                "n_words": int(row["n_words"]),
                "n_tokens": int(row["n_tokens"]),
                "top_terms": top_terms_for_document(data, position),
            }
        )

    return app


def _int_arg(name: str, default: int, minimum: int, maximum: int | None = None) -> int:
    raw = request.args.get(name)
    if raw is None or raw == "":
        return default
    try:
        value = int(raw)
    except ValueError:
        raise ApiError(400, "invalid_params", f"{name}: oczekiwano liczby całkowitej.") from None
    if value < minimum or (maximum is not None and value > maximum):
        limit = f"{minimum}–{maximum}" if maximum is not None else f"≥ {minimum}"
        raise ApiError(400, "invalid_params", f"{name}: dozwolony zakres to {limit}.")
    return value


def _snippet(text: str) -> str:
    text = " ".join(text.split())
    return text if len(text) <= SNIPPET_LENGTH else text[:SNIPPET_LENGTH].rstrip() + "…"
