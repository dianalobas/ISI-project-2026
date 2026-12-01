"""Wektoryzacja TF-IDF.

Przetworzone teksty (słowa rozdzielone spacjami) zamieniane są na rzadką macierz
o wymiarach (liczba dokumentów × liczba termów). Każdy wiersz jest znormalizowany
do długości 1 (norma L2), dzięki czemu odległość euklidesowa między dokumentami
jest monotonicznie powiązana z odległością kosinusową.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
from scipy.sparse import csr_matrix
from sklearn.feature_extraction.text import TfidfVectorizer

DEFAULT_MAX_FEATURES = 5000
DEFAULT_MIN_DF = 2
DEFAULT_MAX_DF = 0.8
DEFAULT_NGRAM_MAX = 1


class VectorizationError(Exception):
    """Z podanych tekstów nie da się zbudować macierzy TF-IDF."""


@dataclass
class TfidfResult:
    matrix: csr_matrix          # (n_dokumentów, n_termów), wiersze znormalizowane L2
    feature_names: np.ndarray   # term odpowiadający każdej kolumnie macierzy
    vectorizer: TfidfVectorizer  # dopasowany wektoryzator (słownik + wagi IDF)


def build_tfidf(
    texts: Sequence[str],
    max_features: int | None = DEFAULT_MAX_FEATURES,
    min_df: int = DEFAULT_MIN_DF,
    max_df: float = DEFAULT_MAX_DF,
    ngram_max: int = DEFAULT_NGRAM_MAX,
) -> TfidfResult:
    """Buduje macierz TF-IDF dla wcześniej przetworzonych tekstów.

    max_features – maksymalna liczba termów (najczęstsze w całym zbiorze),
    min_df       – term musi wystąpić w co najmniej tylu dokumentach,
    max_df       – term może wystąpić najwyżej w takiej części dokumentów (0–1),
    ngram_max    – 1 = pojedyncze słowa, 2 = słowa i pary słów (bigramy).
    """
    if len(texts) == 0:
        raise VectorizationError("Brak dokumentów do wektoryzacji.")

    vectorizer = TfidfVectorizer(
        # Teksty są już oczyszczone, więc wystarczy podział po spacjach
        tokenizer=str.split,
        token_pattern=None,
        lowercase=False,
        max_features=max_features,
        min_df=min_df,
        max_df=max_df,
        ngram_range=(1, ngram_max),
        sublinear_tf=True,  # 1 + log(tf): osłabia wpływ wielokrotnych powtórzeń słowa
        norm="l2",
    )
    try:
        matrix = vectorizer.fit_transform(texts)
    except ValueError as exc:
        raise VectorizationError(
            "Po odfiltrowaniu termów słownik jest pusty. Zmniejsz min_df, zwiększ max_df "
            "albo wybierz inną listę stop words."
        ) from exc

    return TfidfResult(
        matrix=csr_matrix(matrix),
        feature_names=vectorizer.get_feature_names_out(),
        vectorizer=vectorizer,
    )
