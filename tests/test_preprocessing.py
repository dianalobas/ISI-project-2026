"""Testy czyszczenia tekstu i usuwania stop words."""

import pytest

from backend.preprocessing import (
    clean_text,
    get_stop_words,
    preprocess_documents,
    preprocess_text,
    tokenize,
)


def test_clean_text_lowercases_and_strips_punctuation_and_digits():
    assert clean_text("Hello, World! 123 times... (really?)") == "hello world times really"


def test_clean_text_removes_urls_emails_and_html():
    text = 'Write to john.doe@example.com or see <a href="x">https://example.com/page?id=1</a> now'

    assert clean_text(text) == "write to or see now"


def test_clean_text_joins_contractions():
    assert clean_text("Don't worry, it's fine") == "dont worry its fine"


def test_clean_text_keeps_polish_letters():
    assert clean_text("Zażółć gęślą jaźń — 2 razy!") == "zażółć gęślą jaźń razy"


@pytest.mark.parametrize("value", ["", "   ", "12345 !!! ...", None, 42])
def test_clean_text_handles_empty_and_non_text_values(value):
    assert clean_text(value) == ""


def test_tokenize_removes_english_stop_words_and_short_tokens():
    tokens = tokenize("The rocket is on the launch pad and we don't know why")

    assert tokens == ["rocket", "launch", "pad", "know"]


def test_tokenize_respects_min_token_length():
    assert tokenize("go to mars", stop_words="none", min_token_length=1) == ["go", "to", "mars"]
    assert tokenize("go to mars", stop_words="none", min_token_length=4) == ["mars"]


def test_polish_stop_words():
    assert preprocess_text("To jest bardzo dobry mecz i nie był nudny", stop_words="polish") == "dobry mecz nudny"


def test_custom_stop_words_collection():
    assert tokenize("red green blue", stop_words={"green"}) == ["red", "blue"]


def test_unknown_stop_words_list_is_rejected():
    with pytest.raises(ValueError, match="Nieznana lista stop words"):
        get_stop_words("klingon")


def test_preprocess_documents_keeps_order_and_length():
    texts = ["Rockets fly to orbit.", "", "Bake the bread!"]

    assert preprocess_documents(texts) == ["rockets fly orbit", "", "bake bread"]
