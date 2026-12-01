"""Przygotowuje wspólny zbiór dokumentów: podzbiór 20 Newsgroups zapisany do CSV.

Zbiór 20 Newsgroups to ok. 18 000 wiadomości z 20 grup dyskusyjnych. Skrypt
wybiera kilka wyraźnie różnych tematycznie grup, usuwa nagłówki, stopki i
cytowane fragmenty wiadomości, odrzuca wpisy zbyt krótkie i zbyt długie, a
następnie losuje taką samą liczbę dokumentów z każdej grupy.

Uruchomienie (z katalogu głównego projektu):

    python scripts/prepare_dataset.py

Przy pierwszym uruchomieniu scikit-learn pobiera archiwum zbioru (ok. 14 MB).
Wynik: data/20newsgroups_subset.csv z kolumnami id, title, text, category.
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

import pandas as pd
from sklearn.datasets import fetch_20newsgroups

CATEGORIES = [
    "comp.graphics",
    "rec.sport.hockey",
    "sci.med",
    "sci.space",
    "talk.politics.mideast",
]
PER_CATEGORY = 200
MIN_WORDS = 40
MAX_WORDS = 500
RANDOM_STATE = 42

OUTPUT = Path(__file__).resolve().parent.parent / "data" / "20newsgroups_subset.csv"

_SUBJECT_RE = re.compile(r"^Subject:\s*(.*)$", re.MULTILINE | re.IGNORECASE)
_REPLY_PREFIX_RE = re.compile(r"^(\s*(re|fwd?)\s*:\s*)+", re.IGNORECASE)


def extract_title(raw_message: str) -> str:
    """Wyciąga temat wiadomości z nagłówka „Subject:” (bez przedrostków „Re:”)."""
    header = raw_message.split("\n\n", 1)[0]
    match = _SUBJECT_RE.search(header)
    if not match:
        return ""
    return _REPLY_PREFIX_RE.sub("", match.group(1)).strip()


def build_dataset(data_home: str | None = None) -> pd.DataFrame:
    common = dict(subset="all", categories=CATEGORIES, shuffle=False, data_home=data_home)
    # Ta sama kolejność dokumentów w obu wywołaniach: raz pełne wiadomości (dla tematu),
    # raz sama treść bez nagłówków, stopek i cytatów.
    raw = fetch_20newsgroups(**common)
    body = fetch_20newsgroups(**common, remove=("headers", "footers", "quotes"))

    frame = pd.DataFrame(
        {
            "title": [extract_title(message) for message in raw.data],
            "text": [" ".join(text.split()) for text in body.data],
            "category": [body.target_names[target] for target in body.target],
        }
    )
    n_words = frame["text"].str.split().str.len()
    frame = frame[(n_words >= MIN_WORDS) & (n_words <= MAX_WORDS)]
    frame = frame.drop_duplicates(subset="text")

    sampled = (
        frame.groupby("category", group_keys=False)
        .sample(n=PER_CATEGORY, random_state=RANDOM_STATE)
        .sample(frac=1, random_state=RANDOM_STATE)  # wymieszanie kolejności kategorii
        .reset_index(drop=True)
    )
    sampled.insert(0, "id", [f"ng-{i:04d}" for i in range(1, len(sampled) + 1)])
    return sampled


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--data-home", default=None, help="katalog na pobrane archiwum (domyślnie ~/scikit_learn_data)")
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()

    dataset = build_dataset(args.data_home)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    dataset.to_csv(args.output, index=False, encoding="utf-8")

    print(f"Zapisano {len(dataset)} dokumentów do {args.output}")
    print(dataset["category"].value_counts().sort_index().to_string())


if __name__ == "__main__":
    main()
