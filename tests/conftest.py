"""Wspólne dane testowe (fixtures) dla wszystkich testów."""

import json
import shutil
from pathlib import Path

import numpy as np
import pytest
from sklearn.datasets import make_blobs

from backend.app import create_app

PROJECT_DIR = Path(__file__).resolve().parent.parent
MINI_DATASET = PROJECT_DIR / "data" / "przyklad_mini.json"
MAIN_DATASET = PROJECT_DIR / "data" / "20newsgroups_subset.csv"


@pytest.fixture
def mini_dataset_path() -> Path:
    """Mini zbiór: 30 dokumentów w 3 wyraźnie różnych tematach."""
    return MINI_DATASET


@pytest.fixture
def csv_file(tmp_path: Path) -> Path:
    """Mały poprawny plik CSV z czterema dokumentami w dwóch kategoriach."""
    path = tmp_path / "docs.csv"
    path.write_text(
        "id,title,text,category\n"
        'a1,Rocket,"The rocket reached orbit, and the satellite was released.",space\n'
        'a2,Orbit,"A satellite in orbit sends pictures of the planet.",space\n'
        'b1,Soup,"Cook the soup with onion, garlic and salt.",cooking\n'
        'b2,Bread,"Bake the bread with flour, salt and water.",cooking\n',
        encoding="utf-8",
    )
    return path


@pytest.fixture
def json_file(tmp_path: Path) -> Path:
    """Mały poprawny plik JSON: lista obiektów bez identyfikatorów i kategorii."""
    path = tmp_path / "docs.json"
    documents = [
        {"title": "Mecz", "text": "Drużyna wygrała mecz po golu w ostatniej minucie."},
        {"title": "Zupa", "text": "Ugotuj zupę z cebulą, czosnkiem i solą."},
        {"title": "Pusty", "text": "   "},
    ]
    path.write_text(json.dumps(documents, ensure_ascii=False), encoding="utf-8")
    return path


@pytest.fixture
def client(tmp_path: Path):
    """Klient testowy API pracujący na kopii mini zbioru w katalogu tymczasowym."""
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    shutil.copy(MINI_DATASET, data_dir / MINI_DATASET.name)
    app = create_app(data_dir=data_dir, upload_dir=data_dir / "uploads")
    app.config["TESTING"] = True
    return app.test_client()


@pytest.fixture
def blobs():
    """Syntetyczne dane o znanej strukturze: 3 dobrze rozdzielone skupiska po 40 punktów.

    Dane referencyjne do testów metryk jakości klasteryzacji w etapie 2 — dla
    prawdziwych etykiet Silhouette powinien być wysoki, a Davies-Bouldin niski.
    Zwraca (X, y): macierz cech i prawdziwe etykiety skupisk.
    """
    X, y = make_blobs(n_samples=120, centers=3, cluster_std=0.6, random_state=42)
    return X.astype(np.float64), y
