"""Wczytywanie zbiorów dokumentów z plików CSV i JSON.

Każdy zbiór jest sprowadzany do tej samej tabeli z kolumnami:

    id        – identyfikator dokumentu (tekst, unikalny w zbiorze),
    title     – tytuł dokumentu (może być pusty),
    text      – treść dokumentu (wymagana),
    category  – kategoria / etykieta referencyjna (może być pusta).

Kolumna z treścią jest wymagana; pozostałe są uzupełniane automatycznie.
Kategoria służy wyłącznie do opisu zbioru i późniejszej oceny wyników —
algorytmy klasteryzacji jej nie widzą.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from .config import ALLOWED_EXTENSIONS

# Dopuszczalne nazwy kolumn (porównywane bez rozróżniania wielkości liter)
TEXT_COLUMNS = ("text", "content", "body", "document", "tekst", "tresc", "treść")
TITLE_COLUMNS = ("title", "subject", "headline", "tytul", "tytuł")
CATEGORY_COLUMNS = ("category", "label", "topic", "class", "kategoria", "etykieta")
ID_COLUMNS = ("id", "doc_id", "document_id")

# Klucze, pod którymi lista dokumentów może być zagnieżdżona w pliku JSON
JSON_LIST_KEYS = ("documents", "data", "items", "records")

STANDARD_COLUMNS = ["id", "title", "text", "category"]


class DatasetError(Exception):
    """Zbiór danych nie istnieje, ma zły format albo nie zawiera dokumentów."""


@dataclass(frozen=True)
class DatasetInfo:
    """Opis pliku ze zbiorem dokumentów widocznego w aplikacji."""

    id: str
    path: Path
    format: str
    size_bytes: int
    source: str  # "builtin" – dostarczony z projektem, "upload" – wgrany przez użytkownika

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.path.stem,
            "format": self.format,
            "size_bytes": self.size_bytes,
            "source": self.source,
        }


def list_datasets(data_dir: Path, upload_dir: Path | None = None) -> list[DatasetInfo]:
    """Zwraca zbiory dostępne w katalogu danych oraz w katalogu wgranych plików."""
    datasets: list[DatasetInfo] = []
    for directory, source in ((data_dir, "builtin"), (upload_dir, "upload")):
        if directory is None or not directory.is_dir():
            continue
        for path in sorted(directory.iterdir()):
            if path.is_file() and path.suffix.lower() in ALLOWED_EXTENSIONS:
                datasets.append(
                    DatasetInfo(
                        id=path.name,
                        path=path,
                        format=path.suffix.lower().lstrip("."),
                        size_bytes=path.stat().st_size,
                        source=source,
                    )
                )
    return datasets


def find_dataset(dataset_id: str, data_dir: Path, upload_dir: Path | None = None) -> DatasetInfo:
    """Wyszukuje zbiór po identyfikatorze (nazwie pliku).

    Identyfikator jest porównywany z listą istniejących plików, więc nie da się
    nim wskazać pliku spoza katalogów danych.
    """
    for info in list_datasets(data_dir, upload_dir):
        if info.id == dataset_id:
            return info
    raise DatasetError(f"Nie znaleziono zbioru danych „{dataset_id}”.")


def load_documents(path: str | Path) -> pd.DataFrame:
    """Wczytuje plik CSV lub JSON i zwraca tabelę dokumentów w standardowym układzie.

    Dokumenty bez treści są pomijane. Liczba wczytanych wierszy (przed pominięciem
    pustych) jest dostępna w ``df.attrs["n_loaded"]``.
    """
    path = Path(path)
    if not path.is_file():
        raise DatasetError(f"Plik „{path.name}” nie istnieje.")

    suffix = path.suffix.lower()
    if suffix == ".csv":
        raw = _read_csv(path)
    elif suffix == ".json":
        raw = _read_json(path)
    else:
        raise DatasetError(
            f"Nieobsługiwany format pliku „{suffix or path.name}”. Dozwolone: CSV, JSON."
        )

    return _normalize(raw, path.name)


def _detect_separator(path: Path) -> str:
    """Rozpoznaje separator kolumn na podstawie wiersza nagłówka."""
    with path.open(encoding="utf-8-sig", newline="") as handle:
        header = handle.readline()
    counts = {separator: header.count(separator) for separator in (",", ";", "\t", "|")}
    best = max(counts, key=counts.get)
    return best if counts[best] > 0 else ","


def _read_csv(path: Path) -> pd.DataFrame:
    try:
        return pd.read_csv(
            path, sep=_detect_separator(path), dtype=str, keep_default_na=False,
            encoding="utf-8-sig",
        )
    except pd.errors.EmptyDataError as exc:
        raise DatasetError(f"Plik „{path.name}” jest pusty.") from exc
    except UnicodeDecodeError as exc:
        raise DatasetError(f"Plik „{path.name}” nie jest zapisany w kodowaniu UTF-8.") from exc
    except (pd.errors.ParserError, ValueError) as exc:
        raise DatasetError(f"Nie udało się odczytać pliku CSV „{path.name}”: {exc}") from exc


def _read_json(path: Path) -> pd.DataFrame:
    try:
        content = path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as exc:
        raise DatasetError(f"Plik „{path.name}” nie jest zapisany w kodowaniu UTF-8.") from exc

    if not content.strip():
        raise DatasetError(f"Plik „{path.name}” jest pusty.")

    try:
        payload = json.loads(content)
    except json.JSONDecodeError:
        # Format JSON Lines: jeden dokument (obiekt) w każdej linii
        try:
            payload = [json.loads(line) for line in content.splitlines() if line.strip()]
        except json.JSONDecodeError as exc:
            raise DatasetError(f"Plik „{path.name}” nie zawiera poprawnego JSON-a.") from exc

    if isinstance(payload, dict):
        for key in JSON_LIST_KEYS:
            if isinstance(payload.get(key), list):
                payload = payload[key]
                break

    if not isinstance(payload, list) or not all(isinstance(item, dict) for item in payload):
        raise DatasetError(
            f"Plik „{path.name}” powinien zawierać listę dokumentów (obiektów JSON) "
            "albo obiekt z listą pod kluczem „documents”."
        )
    return pd.DataFrame(payload)


def _pick_column(columns: dict[str, str], candidates: tuple[str, ...]) -> str | None:
    """Zwraca oryginalną nazwę pierwszej pasującej kolumny albo None."""
    for candidate in candidates:
        if candidate in columns:
            return columns[candidate]
    return None


def _to_str(value: object) -> str:
    if isinstance(value, str):
        return value.strip()
    if value is None or value is pd.NA or (isinstance(value, float) and value != value):
        return ""  # brak wartości (None / NA / NaN)
    return str(value).strip()


def _as_text(series: pd.Series) -> pd.Series:
    """Zamienia wartości kolumny na napisy bez białych znaków na brzegach."""
    return pd.Series([_to_str(value) for value in series], index=series.index, dtype=object)


def _normalize(raw: pd.DataFrame, filename: str) -> pd.DataFrame:
    if raw.empty:
        raise DatasetError(f"Plik „{filename}” nie zawiera żadnych dokumentów.")

    lowered = {str(column).strip().lower(): column for column in raw.columns}

    text_column = _pick_column(lowered, TEXT_COLUMNS)
    if text_column is None:
        raise DatasetError(
            f"W pliku „{filename}” brakuje kolumny z treścią dokumentów. "
            f"Oczekiwana nazwa: {', '.join(TEXT_COLUMNS[:4])}."
        )
    title_column = _pick_column(lowered, TITLE_COLUMNS)
    category_column = _pick_column(lowered, CATEGORY_COLUMNS)
    id_column = _pick_column(lowered, ID_COLUMNS)

    documents = pd.DataFrame({"text": _as_text(raw[text_column])})
    documents["title"] = _as_text(raw[title_column]) if title_column else ""
    documents["category"] = _as_text(raw[category_column]) if category_column else ""

    ids = _as_text(raw[id_column]) if id_column else None
    if ids is None or (ids == "").any() or ids.duplicated().any():
        # Brak identyfikatorów albo są niejednoznaczne — nadajemy własne
        ids = pd.Series([f"doc-{i:05d}" for i in range(1, len(raw) + 1)], index=raw.index)
    documents["id"] = ids

    n_loaded = len(documents)
    documents = documents[documents["text"] != ""].reset_index(drop=True)
    if documents.empty:
        raise DatasetError(f"Plik „{filename}” nie zawiera dokumentów z niepustą treścią.")

    documents = documents[STANDARD_COLUMNS]
    documents.attrs["n_loaded"] = n_loaded
    return documents
