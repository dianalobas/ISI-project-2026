"""Testy wczytywania zbiorów z plików CSV i JSON."""

import json

import pytest

from backend.data_loader import DatasetError, find_dataset, list_datasets, load_documents

COLUMNS = ["id", "title", "text", "category"]


def test_loads_csv_with_standard_columns(csv_file):
    documents = load_documents(csv_file)

    assert list(documents.columns) == COLUMNS
    assert len(documents) == 4
    assert documents["id"].tolist() == ["a1", "a2", "b1", "b2"]
    assert documents.loc[0, "text"].startswith("The rocket reached orbit, and")
    assert set(documents["category"]) == {"space", "cooking"}


def test_loads_json_list_and_generates_ids(json_file):
    documents = load_documents(json_file)

    # dokument z samymi spacjami jest pomijany, ale liczba wczytanych wierszy zostaje
    assert len(documents) == 2
    assert documents.attrs["n_loaded"] == 3
    assert documents["id"].tolist() == ["doc-00001", "doc-00002"]
    assert (documents["category"] == "").all()
    assert "zupę" in documents.loc[1, "text"]


def test_loads_json_with_documents_key(mini_dataset_path):
    documents = load_documents(mini_dataset_path)

    assert len(documents) == 30
    assert documents["category"].value_counts().to_dict() == {"space": 10, "cooking": 10, "football": 10}


def test_loads_json_lines(tmp_path):
    path = tmp_path / "docs.json"
    path.write_text('{"text": "first document"}\n{"text": "second document"}\n', encoding="utf-8")

    assert load_documents(path)["text"].tolist() == ["first document", "second document"]


def test_accepts_alternative_column_names_and_semicolon(tmp_path):
    path = tmp_path / "docs.csv"
    path.write_text("Tytul;Tresc;Kategoria\nMecz;Gol w ostatniej minucie;sport\n", encoding="utf-8")

    documents = load_documents(path)

    assert documents.loc[0, "title"] == "Mecz"
    assert documents.loc[0, "text"] == "Gol w ostatniej minucie"
    assert documents.loc[0, "category"] == "sport"


def test_duplicate_ids_are_replaced(tmp_path):
    path = tmp_path / "docs.csv"
    path.write_text("id,text\n1,first\n1,second\n", encoding="utf-8")

    assert load_documents(path)["id"].tolist() == ["doc-00001", "doc-00002"]


def test_missing_text_column_is_rejected(tmp_path):
    path = tmp_path / "docs.csv"
    path.write_text("id,title\n1,Only a title\n", encoding="utf-8")

    with pytest.raises(DatasetError, match="brakuje kolumny z treścią"):
        load_documents(path)


@pytest.mark.parametrize("content", ["", "id,text\n", "id,text\n1,\n2,   \n"])
def test_file_without_documents_is_rejected(tmp_path, content):
    path = tmp_path / "docs.csv"
    path.write_text(content, encoding="utf-8")

    with pytest.raises(DatasetError):
        load_documents(path)


@pytest.mark.parametrize("content", ["{not json", '"just a string"', json.dumps({"documents": "x"}), "[1, 2, 3]"])
def test_invalid_json_is_rejected(tmp_path, content):
    path = tmp_path / "docs.json"
    path.write_text(content, encoding="utf-8")

    with pytest.raises(DatasetError):
        load_documents(path)


def test_unsupported_format_and_missing_file_are_rejected(tmp_path):
    text_file = tmp_path / "docs.txt"
    text_file.write_text("some text", encoding="utf-8")

    with pytest.raises(DatasetError, match="Nieobsługiwany format"):
        load_documents(text_file)
    with pytest.raises(DatasetError, match="nie istnieje"):
        load_documents(tmp_path / "missing.csv")


def test_list_and_find_datasets(tmp_path, csv_file):
    uploads = tmp_path / "uploads"
    uploads.mkdir()
    (uploads / "own.json").write_text('[{"text": "x"}]', encoding="utf-8")
    (tmp_path / "notes.txt").write_text("ignored", encoding="utf-8")

    datasets = list_datasets(tmp_path, uploads)

    assert [(info.id, info.source) for info in datasets] == [("docs.csv", "builtin"), ("own.json", "upload")]
    assert find_dataset("own.json", tmp_path, uploads).format == "json"
    with pytest.raises(DatasetError):
        find_dataset("../docs.csv", tmp_path, uploads)
