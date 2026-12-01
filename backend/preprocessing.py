"""Czyszczenie i wstępne przetwarzanie tekstów.

Kolejne kroki dla każdego dokumentu:

    1. usunięcie adresów URL, adresów e-mail i znaczników HTML,
    2. zamiana na małe litery,
    3. usunięcie cyfr, interpunkcji i pozostałych znaków niebędących literami,
    4. usunięcie zbyt krótkich słów,
    5. usunięcie stop words.

Wynikiem jest napis złożony ze słów rozdzielonych pojedynczą spacją — w takiej
postaci tekst trafia do wektoryzatora TF-IDF.
"""

from __future__ import annotations

import re
from collections.abc import Iterable

from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS

_URL_RE = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)
_EMAIL_RE = re.compile(r"\S+@\S+\.\S+")
_HTML_TAG_RE = re.compile(r"<[^>]+>")
_APOSTROPHE_RE = re.compile(r"['’`]")
# Słowo = ciąg liter (także ze znakami diakrytycznymi); cyfry i „_” nie są literami
_WORD_RE = re.compile(r"[^\W\d_]+")

# Formy powstające po usunięciu apostrofu (don't -> dont), których nie ma na liście scikit-learn
_ENGLISH_EXTRA = {
    "aint", "arent", "didnt", "doesnt", "dont", "hadnt", "havent", "isnt", "shouldnt",
    "wasnt", "werent", "wont", "wouldnt", "youre", "youve", "youll", "theyre", "theyve",
    "thats", "theres", "whats", "heres", "lets", "ive", "ill", "does", "did", "just",
    "youd", "theyd", "theyll", "weve", "hes", "shes", "whos", "wouldve", "couldve", "shouldve",
}

_POLISH = {
    "aby", "ale", "albo", "ani", "aż", "bardzo", "bez", "bo", "bowiem", "być", "był",
    "była", "było", "były", "będą", "będzie", "byłby", "choć", "chyba", "ciebie", "cię",
    "co", "coś", "czy", "czyli", "często", "dla", "dlaczego", "dlatego", "do", "dobrze",
    "dopiero", "gdy", "gdyby", "gdyż", "gdzie", "go", "ich", "ile", "im", "inne", "inny",
    "innych", "iż", "ja", "jak", "jakie", "jako", "jakiś", "je", "jeden", "jedna", "jedno",
    "jednak", "jego", "jej", "jemu", "jest", "jestem", "jeszcze", "jeśli", "jeżeli", "już",
    "ją", "każdy", "kiedy", "kilka", "kto", "która", "które", "którego", "której", "który",
    "których", "którym", "ktoś", "lecz", "lub", "ma", "mają", "mam", "mi", "mieć", "między",
    "mnie", "mogą", "moja", "moje", "może", "można", "mój", "mu", "musi", "my", "na", "nad",
    "nam", "nas", "nasz", "nasza", "nasze", "natomiast", "nawet", "nic", "nich", "nie",
    "niego", "niej", "niemu", "nigdy", "nim", "nimi", "niż", "no", "nią", "oczywiście",
    "od", "około", "on", "ona", "one", "oni", "ono", "oraz", "po", "pod", "podczas",
    "ponieważ", "potem", "poza", "przed", "przede", "przez", "przy", "raz", "razie",
    "również", "sam", "sama", "się", "skąd", "sobie", "sposób", "swoje", "są", "ta", "tak",
    "taka", "taki", "takie", "także", "tam", "te", "tego", "tej", "temu", "ten", "teraz",
    "też", "to", "tobie", "tu", "tutaj", "twoja", "twoje", "twój", "ty", "tych", "tylko",
    "tym", "tę", "trzeba", "wam", "was", "wasz", "we", "według", "wiele", "wielu", "więc",
    "wszystko", "wszyscy", "wszystkich", "właśnie", "wtedy", "wy", "za", "zawsze", "ze",
    "znowu", "że", "żeby",
}

STOP_WORDS: dict[str, frozenset[str]] = {
    "english": frozenset(ENGLISH_STOP_WORDS) | frozenset(_ENGLISH_EXTRA),
    "polish": frozenset(_POLISH),
    "none": frozenset(),
}

DEFAULT_LANGUAGE = "english"
DEFAULT_MIN_TOKEN_LENGTH = 3


def get_stop_words(language: str = DEFAULT_LANGUAGE) -> frozenset[str]:
    """Zwraca listę stop words dla języka: „english”, „polish” albo „none”."""
    try:
        return STOP_WORDS[language]
    except KeyError:
        raise ValueError(
            f"Nieznana lista stop words „{language}”. Dostępne: {', '.join(STOP_WORDS)}."
        ) from None


def clean_text(text: str) -> str:
    """Usuwa zbędne znaki: adresy, znaczniki HTML, cyfry i interpunkcję; zamienia na małe litery."""
    if not isinstance(text, str):
        return ""
    text = _URL_RE.sub(" ", text)
    text = _EMAIL_RE.sub(" ", text)
    text = _HTML_TAG_RE.sub(" ", text)
    text = _APOSTROPHE_RE.sub("", text)
    return " ".join(_WORD_RE.findall(text.lower()))


def tokenize(
    text: str,
    stop_words: Iterable[str] | str = DEFAULT_LANGUAGE,
    min_token_length: int = DEFAULT_MIN_TOKEN_LENGTH,
) -> list[str]:
    """Czyści tekst i zwraca listę słów bez stop words i zbyt krótkich wyrazów."""
    words = get_stop_words(stop_words) if isinstance(stop_words, str) else frozenset(stop_words)
    return [
        token
        for token in clean_text(text).split()
        if len(token) >= min_token_length and token not in words
    ]


def preprocess_text(
    text: str,
    stop_words: Iterable[str] | str = DEFAULT_LANGUAGE,
    min_token_length: int = DEFAULT_MIN_TOKEN_LENGTH,
) -> str:
    """Zwraca przetworzony tekst: słowa rozdzielone spacjami."""
    return " ".join(tokenize(text, stop_words, min_token_length))


def preprocess_documents(
    texts: Iterable[str],
    stop_words: Iterable[str] | str = DEFAULT_LANGUAGE,
    min_token_length: int = DEFAULT_MIN_TOKEN_LENGTH,
) -> list[str]:
    """Przetwarza kolekcję dokumentów; kolejność wyników odpowiada kolejności wejścia."""
    words = get_stop_words(stop_words) if isinstance(stop_words, str) else frozenset(stop_words)
    return [preprocess_text(text, words, min_token_length) for text in texts]
