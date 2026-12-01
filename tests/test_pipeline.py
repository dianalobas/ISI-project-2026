"""Testy TF-IDF oraz całego potoku przetwarzania."""

import json

import numpy as np
import pandas as pd
import pytest

from backend.data_loader import load_documents
from backend.pipeline import (
    ParamsError,
    PipelineParams,
    process_dataset,
    process_documents,
    summarize,
    top_terms_for_document,
)
from backend.preprocessing import get_stop_words
from backend.vectorizer import VectorizationError, build_tfidf


# ---------------------------------------------------------------- TF-IDF

def test_tfidf_shape_and_vocabulary():
    texts = ["rocket orbit satellite", "rocket launch orbit", "soup onion garlic", "soup bread salt"]

    result = build_tfidf(texts, min_df=1, max_df=1.0)

    assert result.matrix.shape == (4, 9)  # 4 dokumenty × 9 różnych słów
    assert sorted(result.feature_names) == sorted(set(" ".join(texts).split()))


def test_tfidf_rows_have_unit_length():
    texts = ["rocket orbit satellite", "rocket launch orbit", "soup onion garlic"]

    matrix = build_tfidf(texts, min_df=1, max_df=1.0).matrix

    norms = np.sqrt(matrix.multiply(matrix).sum(axis=1))
    assert np.allclose(norms, 1.0)


def test_tfidf_rare_term_weighs_more_than_common_one():
    # „rocket” jest w każdym dokumencie, „satellite” tylko w pierwszym
    result = build_tfidf(["rocket satellite", "rocket orbit", "rocket launch"], min_df=1, max_df=1.0)
    weights = dict(zip(result.feature_names, result.matrix[0].toarray().ravel()))

    assert weights["satellite"] > weights["rocket"] > 0


def test_tfidf_min_df_max_df_and_max_features_limit_vocabulary():
    texts = ["common alpha beta", "common alpha gamma", "common delta", "common epsilon"]

    assert "common" not in build_tfidf(texts, min_df=1, max_df=0.75).feature_names
    assert list(build_tfidf(texts, min_df=2, max_df=1.0).feature_names) == ["alpha", "common"]
    assert build_tfidf(texts, min_df=1, max_df=1.0, max_features=3).matrix.shape[1] == 3


def test_tfidf_bigrams():
    names = build_tfidf(["space station orbit", "space station crew"], min_df=1, max_df=1.0, ngram_max=2).feature_names

    assert "space station" in names


def test_tfidf_is_deterministic():
    texts = ["rocket orbit satellite", "rocket launch orbit", "soup onion garlic"]

    first = build_tfidf(texts, min_df=1, max_df=1.0).matrix
    second = build_tfidf(texts, min_df=1, max_df=1.0).matrix

    assert (first != second).nnz == 0


@pytest.mark.parametrize("texts", [[], ["", ""], ["alpha", "beta"]])
def test_tfidf_empty_vocabulary_is_reported(texts):
    with pytest.raises(VectorizationError):
        build_tfidf(texts, min_df=2, max_df=1.0)


# --------------------------------------------------------------- parametry

def test_params_defaults_and_conversion_from_request():
    params = PipelineParams.from_dict({"max_features": "2000", "max_df": "0.5", "min_df": 3.0, "stop_words": ""})

    assert (params.max_features, params.max_df, params.min_df) == (2000, 0.5, 3)
    assert params.stop_words == PipelineParams().stop_words
    assert PipelineParams.from_dict(None) == PipelineParams()


@pytest.mark.parametrize(
    "raw",
    [
        {"max_features": 5},
        {"max_features": "abc"},
        {"min_df": 0},
        {"min_df": 1.5},
        {"max_df": 0},
        {"max_df": 1.2},
        {"ngram_max": 4},
        {"min_token_length": True},
        {"stop_words": "klingon"},
        {"unknown": 1},
        ["not", "an", "object"],
    ],
)
def test_invalid_params_are_rejected(raw):
    with pytest.raises(ParamsError):
        PipelineParams.from_dict(raw)


# ------------------------------------------------------------------ potok

def test_process_dataset_returns_consistent_data(mini_dataset_path):
    data = process_dataset(mini_dataset_path)

    assert data.dataset_id == "przyklad_mini.json"
    assert data.n_documents == 30 == len(data.documents)
    assert data.matrix.shape == (data.n_documents, data.n_features)
    assert len(data.feature_names) == data.n_features
    assert sum(data.removed.values()) == 0
    assert not set(data.feature_names) & get_stop_words("english")
    assert (data.documents["n_tokens"] <= data.documents["n_words"]).all()


def test_documents_of_one_topic_are_closer_to_each_other(mini_dataset_path):
    """Podstawa klasteryzacji: średnie podobieństwo kosinusowe wewnątrz tematu > między tematami."""
    data = process_dataset(mini_dataset_path)
    similarity = (data.matrix @ data.matrix.T).toarray()
    categories = data.documents["category"].to_numpy()
    same = categories[:, None] == categories[None, :]
    off_diagonal = ~np.eye(len(categories), dtype=bool)

    assert similarity[same & off_diagonal].mean() > 5 * similarity[~same].mean()


def test_documents_without_usable_words_are_dropped():
    documents = pd.DataFrame(
        {
            "id": ["1", "2", "3", "4", "5"],
            "title": "",
            "text": [
                "rocket orbit satellite",
                "rocket orbit launch",
                "12345 !!! 678",             # brak słów po czyszczeniu
                "the and of with",           # same stop words
                "zebra xylophone quartz",    # słowa spoza słownika (min_df=2)
            ],
            "category": "",
        }
    )

    data = process_documents(documents, PipelineParams(min_df=2, max_df=1.0))

    assert data.documents["id"].tolist() == ["1", "2"]
    assert data.removed == {"empty_text": 0, "empty_after_cleaning": 2, "empty_vector": 1}
    assert data.matrix.shape[0] == 2
    assert data.n_loaded == 5


def test_only_unusable_documents_raise_error():
    documents = pd.DataFrame({"id": ["1"], "title": [""], "text": ["123 456"], "category": [""]})

    with pytest.raises(VectorizationError):
        process_documents(documents)


def test_summary_is_json_serializable_and_consistent(mini_dataset_path):
    data = process_dataset(mini_dataset_path)
    summary = json.loads(json.dumps(summarize(data)))

    assert summary["counts"] == {
        "loaded": 30, "documents": 30, "removed": 0,
        "removed_detail": {"empty_text": 0, "empty_after_cleaning": 0, "empty_vector": 0},
        "categories": 3,
    }
    assert summary["tfidf"]["shape"] == [30, data.n_features]
    assert 0 < summary["tfidf"]["density"] <= 1
    assert sum(bin_["count"] for bin_ in summary["lengths"]["histogram"]) == 30
    assert [category["name"] for category in summary["categories"]] == ["cooking", "football", "space"]
    assert "orbit" in next(c for c in summary["categories"] if c["name"] == "space")["top_terms"]
    scores = [term["mean_tfidf"] for term in summary["top_terms"]]
    assert scores == sorted(scores, reverse=True)


def test_summary_without_categories(json_file):
    data = process_documents(load_documents(json_file), PipelineParams(stop_words="polish", min_df=1, max_df=1.0))
    summary = summarize(data)

    assert summary["has_categories"] is False
    assert summary["counts"]["categories"] == 0
    assert summary["counts"]["removed_detail"]["empty_text"] == 1


def test_top_terms_for_document(mini_dataset_path):
    data = process_dataset(mini_dataset_path)
    row = data.documents.index[data.documents["id"] == "cook-02"][0]

    terms = top_terms_for_document(data, int(row), top_n=5)

    assert len(terms) == 5
    assert {"bread", "dough"} & {term["term"] for term in terms}
    assert [term["tfidf"] for term in terms] == sorted((term["tfidf"] for term in terms), reverse=True)
