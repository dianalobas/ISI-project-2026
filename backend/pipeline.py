"""Potok przetwarzania: plik ze zbiorem → oczyszczone teksty → macierz TF-IDF.

Najważniejsza funkcja to :func:`process_dataset`. Zwraca obiekt
:class:`ProcessedData`, który jest wspólnym wejściem dla wszystkich algorytmów
klasteryzacji (``data.matrix``) oraz źródłem informacji o zbiorze dla interfejsu
(:func:`summarize`).
"""

from __future__ import annotations

import time
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix
from sklearn.feature_extraction.text import TfidfVectorizer

from .data_loader import load_documents
from .preprocessing import (
    DEFAULT_LANGUAGE,
    DEFAULT_MIN_TOKEN_LENGTH,
    STOP_WORDS,
    preprocess_documents,
)
from .vectorizer import (
    DEFAULT_MAX_DF,
    DEFAULT_MAX_FEATURES,
    DEFAULT_MIN_DF,
    DEFAULT_NGRAM_MAX,
    VectorizationError,
    build_tfidf,
)

NO_CATEGORY = "(brak kategorii)"


class ParamsError(ValueError):
    """Nieprawidłowa wartość parametru przetwarzania."""


@dataclass(frozen=True)
class PipelineParams:
    """Parametry czyszczenia tekstu i TF-IDF."""

    stop_words: str = DEFAULT_LANGUAGE
    min_token_length: int = DEFAULT_MIN_TOKEN_LENGTH
    max_features: int = DEFAULT_MAX_FEATURES
    min_df: int = DEFAULT_MIN_DF
    max_df: float = DEFAULT_MAX_DF
    ngram_max: int = DEFAULT_NGRAM_MAX

    def __post_init__(self) -> None:
        if self.stop_words not in STOP_WORDS:
            raise ParamsError(
                f"stop_words: dozwolone wartości to {', '.join(STOP_WORDS)}."
            )
        _check_range("min_token_length", self.min_token_length, 1, 10)
        _check_range("max_features", self.max_features, 10, 50_000)
        _check_range("min_df", self.min_df, 1, 1_000)
        _check_range("ngram_max", self.ngram_max, 1, 3)
        if not 0 < self.max_df <= 1:
            raise ParamsError("max_df: wartość musi należeć do przedziału (0, 1].")

    @classmethod
    def from_dict(cls, raw: Mapping | None) -> "PipelineParams":
        """Tworzy parametry ze słownika (np. z treści żądania); brakujące pola = domyślne."""
        raw = raw or {}
        if not isinstance(raw, Mapping):
            raise ParamsError("Parametry muszą być obiektem JSON.")
        unknown = set(raw) - set(cls.__dataclass_fields__)
        if unknown:
            raise ParamsError(f"Nieznane parametry: {', '.join(sorted(unknown))}.")

        values: dict = {}
        for name, value in raw.items():
            if value is None or value == "":
                continue
            try:
                if name == "stop_words":
                    values[name] = str(value)
                elif name == "max_df":
                    values[name] = float(value)
                else:
                    if isinstance(value, bool) or float(value) != int(float(value)):
                        raise ValueError
                    values[name] = int(float(value))
            except (TypeError, ValueError):
                raise ParamsError(f"{name}: nieprawidłowa wartość „{value}”.") from None
        return cls(**values)

    def to_dict(self) -> dict:
        return asdict(self)


def _check_range(name: str, value: int, low: int, high: int) -> None:
    if not isinstance(value, int) or isinstance(value, bool) or not low <= value <= high:
        raise ParamsError(f"{name}: wartość musi być liczbą całkowitą z zakresu {low}–{high}.")


@dataclass
class ProcessedData:
    """Zbiór dokumentów po czyszczeniu i wektoryzacji TF-IDF.

    Wiersz ``i`` w ``documents`` odpowiada wierszowi ``i`` w ``matrix``.
    """

    dataset_id: str
    params: PipelineParams
    documents: pd.DataFrame       # id, title, text, category, clean_text, n_words, n_tokens
    matrix: csr_matrix            # TF-IDF: (n_dokumentów, n_termów), wiersze znormalizowane L2
    feature_names: np.ndarray     # term dla każdej kolumny macierzy
    vectorizer: TfidfVectorizer
    n_loaded: int                 # liczba wierszy w pliku
    removed: dict[str, int]       # odrzucone dokumenty w podziale na przyczynę
    processing_time_ms: float
    processed_at: str

    @property
    def n_documents(self) -> int:
        return self.matrix.shape[0]

    @property
    def n_features(self) -> int:
        return self.matrix.shape[1]


def process_documents(
    documents: pd.DataFrame,
    params: PipelineParams | None = None,
    dataset_id: str = "",
) -> ProcessedData:
    """Czyści dokumenty i buduje dla nich macierz TF-IDF.

    ``documents`` to tabela w układzie zwracanym przez ``load_documents``.
    Dokumenty, w których po przetworzeniu nie zostało żadne słowo ze słownika,
    są odrzucane — wektor zerowy nie ma kierunku, więc nie da się policzyć jego
    podobieństwa do innych dokumentów.
    """
    params = params or PipelineParams()
    started = time.perf_counter()
    n_loaded = int(documents.attrs.get("n_loaded", len(documents)))
    removed = {"empty_text": n_loaded - len(documents)}

    documents = documents.reset_index(drop=True).copy()
    documents["clean_text"] = preprocess_documents(
        documents["text"], params.stop_words, params.min_token_length
    )
    documents["n_words"] = documents["text"].str.split().str.len()
    documents["n_tokens"] = documents["clean_text"].str.split().str.len()

    has_tokens = documents["n_tokens"] > 0
    removed["empty_after_cleaning"] = int((~has_tokens).sum())
    documents = documents[has_tokens].reset_index(drop=True)
    if documents.empty:
        raise VectorizationError(
            "Po czyszczeniu żaden dokument nie zawiera słów. Sprawdź zbiór i listę stop words."
        )

    tfidf = build_tfidf(
        documents["clean_text"].tolist(),
        max_features=params.max_features,
        min_df=params.min_df,
        max_df=params.max_df,
        ngram_max=params.ngram_max,
    )

    has_vector = np.diff(tfidf.matrix.indptr) > 0
    removed["empty_vector"] = int((~has_vector).sum())
    matrix = tfidf.matrix[has_vector]
    documents = documents[has_vector].reset_index(drop=True)

    return ProcessedData(
        dataset_id=dataset_id,
        params=params,
        documents=documents,
        matrix=matrix,
        feature_names=tfidf.feature_names,
        vectorizer=tfidf.vectorizer,
        n_loaded=n_loaded,
        removed=removed,
        processing_time_ms=round((time.perf_counter() - started) * 1000, 1),
        processed_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
    )


def process_dataset(path: str | Path, params: PipelineParams | None = None) -> ProcessedData:
    """Wczytuje plik CSV/JSON i zwraca przetworzone dane gotowe do klasteryzacji."""
    path = Path(path)
    return process_documents(load_documents(path), params, dataset_id=path.name)


# ---------------------------------------------------------------------------
# Podsumowanie zbioru dla interfejsu
# ---------------------------------------------------------------------------

def summarize(data: ProcessedData, top_n: int = 20, top_per_category: int = 6) -> dict:
    """Zwraca podstawowe informacje o przetworzonym zbiorze (do wysłania jako JSON)."""
    documents = data.documents
    matrix = data.matrix
    n_documents, n_features = matrix.shape

    categories = documents["category"].replace("", NO_CATEGORY)
    has_categories = bool((documents["category"] != "").any())
    # Kolejność: od najliczniejszej kategorii, przy remisie alfabetycznie
    category_counts = categories.value_counts().sort_index().sort_values(ascending=False, kind="stable")

    mean_tfidf = np.asarray(matrix.mean(axis=0)).ravel()
    doc_freq = np.asarray((matrix > 0).sum(axis=0)).ravel()
    top_idx = np.argsort(mean_tfidf)[::-1][:top_n]

    category_rows = []
    for name, count in category_counts.items():
        row = {"name": name, "count": int(count), "share": round(count / n_documents, 4)}
        if has_categories and len(category_counts) <= 50:
            mask = (categories == name).to_numpy()
            category_mean = np.asarray(matrix[mask].mean(axis=0)).ravel()
            best = np.argsort(category_mean)[::-1][:top_per_category]
            row["top_terms"] = [str(data.feature_names[i]) for i in best if category_mean[i] > 0]
        category_rows.append(row)

    return {
        "dataset": {"id": data.dataset_id, "name": Path(data.dataset_id).stem},
        "params": data.params.to_dict(),
        "counts": {
            "loaded": data.n_loaded,
            "documents": n_documents,
            "removed": sum(data.removed.values()),
            "removed_detail": data.removed,
            "categories": int(len(category_counts)) if has_categories else 0,
        },
        "tfidf": {
            "n_features": n_features,
            "shape": [n_documents, n_features],
            "nnz": int(matrix.nnz),
            "density": round(matrix.nnz / (n_documents * n_features), 6),
            "avg_terms_per_document": round(matrix.nnz / n_documents, 1),
        },
        "lengths": {
            "words": _describe(documents["n_words"]),
            "tokens": _describe(documents["n_tokens"]),
            "histogram": _histogram(documents["n_tokens"].to_numpy()),
        },
        "has_categories": has_categories,
        "categories": category_rows,
        "top_terms": [
            {
                "term": str(data.feature_names[i]),
                "mean_tfidf": round(float(mean_tfidf[i]), 5),
                "doc_freq": int(doc_freq[i]),
            }
            for i in top_idx
        ],
        "processing_time_ms": data.processing_time_ms,
        "processed_at": data.processed_at,
    }


def _describe(values: pd.Series) -> dict:
    return {
        "mean": round(float(values.mean()), 1),
        "median": round(float(values.median()), 1),
        "min": int(values.min()),
        "max": int(values.max()),
    }


def _histogram(values: np.ndarray, bins: int = 12) -> list[dict]:
    """Histogram długości dokumentów; ostatni przedział zbiera najdłuższe dokumenty."""
    lowest = int(values.min())
    upper = max(int(np.ceil(np.percentile(values, 97.5))), lowest)
    bins = min(bins, upper - lowest + 1)
    step = int(np.ceil((upper - lowest + 1) / bins))
    start = (lowest // step) * step
    edges = np.arange(start, start + step * bins + 1, step)
    counts, _ = np.histogram(np.clip(values, None, edges[-1] - 1), bins=edges)
    overflow = bool((values >= edges[-1]).any())
    result = []
    for i, count in enumerate(counts):
        last = i == len(counts) - 1
        low, high = int(edges[i]), int(edges[i + 1]) - 1
        label = f"{low}+" if last and overflow else (str(low) if low == high else f"{low}–{high}")
        result.append({"label": label, "from": low, "to": None if last and overflow else high, "count": int(count)})
    return result


def top_terms_for_document(data: ProcessedData, row: int, top_n: int = 10) -> list[dict]:
    """Termy o najwyższej wadze TF-IDF w jednym dokumencie."""
    vector = data.matrix.getrow(row)
    order = np.argsort(vector.data)[::-1][:top_n]
    return [
        {"term": str(data.feature_names[vector.indices[i]]), "tfidf": round(float(vector.data[i]), 4)}
        for i in order
    ]
