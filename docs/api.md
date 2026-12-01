# Komunikacja frontend ↔ backend

Frontend (HTML, CSS, JavaScript) i backend (Flask) działają w jednej aplikacji:
Flask serwuje pliki z katalogu `frontend/` pod adresem `/`, a dane udostępnia przez
API pod `/api`. Frontend korzysta z API wyłącznie przez moduł `frontend/js/api.js`.

## Zasady

- Żądania i odpowiedzi mają format **JSON** (wyjątek: wgrywanie pliku — `multipart/form-data`).
- Poprawna odpowiedź ma status `2xx`.
- Błąd ma zawsze tę samą postać i komunikat po polsku, gotowy do pokazania użytkownikowi:

  ```json
  { "error": { "code": "invalid_params", "message": "max_df: wartość musi należeć do przedziału (0, 1]." } }
  ```

- Backend pamięta **jeden aktywny zbiór** — ostatnio przetworzony. Na nim będą działać
  algorytmy klasteryzacji w kolejnych etapach. Stan jest trzymany w pamięci procesu,
  więc po restarcie serwera zbiór trzeba przetworzyć ponownie.

## Punkty końcowe

| Metoda | Adres | Opis |
|---|---|---|
| GET | `/api/health` | Sprawdzenie, czy serwer działa. |
| GET | `/api/datasets` | Lista dostępnych zbiorów i domyślne parametry. |
| POST | `/api/datasets` | Wgranie własnego pliku CSV / JSON. |
| POST | `/api/datasets/<id>/process` | Wczytanie zbioru, czyszczenie tekstu i TF-IDF. |
| GET | `/api/summary` | Podsumowanie aktywnego zbioru. |
| GET | `/api/documents` | Stronicowana lista dokumentów aktywnego zbioru. |
| GET | `/api/documents/<id>` | Jeden dokument w całości. |

### GET /api/datasets

```json
{
  "datasets": [
    { "id": "20newsgroups_subset.csv", "name": "20newsgroups_subset", "format": "csv",
      "size_bytes": 876452, "source": "builtin" }
  ],
  "active": null,
  "default": "20newsgroups_subset.csv",
  "defaults": { "stop_words": "english", "min_token_length": 3, "max_features": 5000,
                "min_df": 2, "max_df": 0.8, "ngram_max": 1 }
}
```

`id` to nazwa pliku. `source`: `builtin` (katalog `data/`) albo `upload` (`data/uploads/`).
`active` to identyfikator aktywnego zbioru albo `null`.

### POST /api/datasets

Formularz `multipart/form-data` z polem `file` (CSV lub JSON, UTF-8, do 20 MB).
Plik jest sprawdzany od razu; niepoprawny nie zostaje na serwerze.

Odpowiedź `201`:

```json
{ "dataset": { "id": "moje_dane.csv", "name": "moje_dane", "format": "csv",
               "size_bytes": 1234, "source": "upload", "n_documents": 250 } }
```

Błędy `400`: `missing_file`, `unsupported_format`, `invalid_dataset`; `413` — plik za duży.

### POST /api/datasets/&lt;id&gt;/process

Treść żądania — parametry przetwarzania; każde pole jest opcjonalne (brak = wartość domyślna):

| Pole | Typ | Zakres | Znaczenie |
|---|---|---|---|
| `stop_words` | tekst | `english`, `polish`, `none` | lista usuwanych stop words |
| `min_token_length` | liczba całkowita | 1–10 | krótsze słowa są usuwane |
| `max_features` | liczba całkowita | 10–50000 | maksymalna liczba termów w słowniku |
| `min_df` | liczba całkowita | 1–1000 | term musi wystąpić w co najmniej tylu dokumentach |
| `max_df` | liczba | (0, 1] | term może wystąpić najwyżej w takiej części dokumentów |
| `ngram_max` | liczba całkowita | 1–3 | 1 = słowa, 2 = także pary słów |

Odpowiedź `200`: `{ "summary": { ... } }` — opis niżej. Zbiór staje się aktywny.

Błędy: `404 dataset_not_found`, `400 invalid_json`, `400 invalid_params`,
`400 invalid_dataset`, `422 vectorization_failed` (po odfiltrowaniu termów słownik jest pusty).

### GET /api/summary

Zwraca `{ "summary": { ... } }` dla aktywnego zbioru albo `404 no_active_dataset`.

```json
{
  "dataset": { "id": "20newsgroups_subset.csv", "name": "20newsgroups_subset" },
  "params": { "stop_words": "english", "min_token_length": 3, "max_features": 5000,
              "min_df": 2, "max_df": 0.8, "ngram_max": 1 },
  "counts": {
    "loaded": 1000, "documents": 1000, "removed": 0,
    "removed_detail": { "empty_text": 0, "empty_after_cleaning": 0, "empty_vector": 0 },
    "categories": 5
  },
  "tfidf": { "n_features": 5000, "shape": [1000, 5000], "nnz": 40553,
             "density": 0.008111, "avg_terms_per_document": 40.6 },
  "lengths": {
    "words":  { "mean": 140.0, "median": 111.0, "min": 40, "max": 497 },
    "tokens": { "mean": 62.6, "median": 48.0, "min": 12, "max": 255 },
    "histogram": [ { "label": "0–14", "from": 0, "to": 14, "count": 2 } ]
  },
  "has_categories": true,
  "categories": [ { "name": "comp.graphics", "count": 200, "share": 0.2,
                    "top_terms": ["graphics", "thanks", "files"] } ],
  "top_terms": [ { "term": "know", "mean_tfidf": 0.01942, "doc_freq": 236 } ],
  "processing_time_ms": 264.3,
  "processed_at": "2026-12-01T16:46:02+00:00"
}
```

- `counts.loaded` — wiersze w pliku; `counts.documents` — dokumenty w analizie (wiersze macierzy TF-IDF).
- `removed_detail` — odrzucone dokumenty: bez treści, bez słów po czyszczeniu, bez słów ze słownika.
- `lengths.words` — liczba słów w oryginalnym tekście; `lengths.tokens` — po czyszczeniu.
- W ostatnim przedziale histogramu `to` może być `null` (przedział otwarty, np. `165+`).
- `categories` to etykiety referencyjne z pliku — algorytmy klasteryzacji ich nie dostają.

### GET /api/documents

Parametry zapytania: `page` (od 1), `per_page` (1–100, domyślnie 20), `q` (szukany
fragment tytułu lub treści), `category`.

```json
{
  "documents": [
    { "id": "ng-0001", "title": "Mississippi River water and catfish: safe?",
      "category": "sci.med", "snippet": "You'd have to purify the river water first…",
      "clean_snippet": "purify river water sure practical…", "n_words": 107, "n_tokens": 45 }
  ],
  "page": 1, "per_page": 20, "total": 1000, "pages": 50
}
```

### GET /api/documents/&lt;id&gt;

```json
{ "document": { "id": "ng-0002", "title": "…", "category": "sci.space",
                "text": "pełna treść", "clean_text": "treść po czyszczeniu",
                "n_words": 151, "n_tokens": 67,
                "top_terms": [ { "term": "sodium", "tfidf": 0.3197 } ] } }
```

Błąd `404 document_not_found`.

## Dane dla algorytmów (wewnątrz backendu)

Algorytmy z etapu 2 nie korzystają z API, tylko z obiektu zwracanego przez potok:

```python
from backend.pipeline import process_dataset

data = process_dataset("data/20newsgroups_subset.csv")
data.matrix          # rzadka macierz TF-IDF (n_dokumentów × n_termów), wiersze znormalizowane L2
data.documents       # tabela: id, title, text, category, clean_text, n_words, n_tokens
data.feature_names   # term dla każdej kolumny macierzy
```

Wiersz `i` tabeli `data.documents` odpowiada wierszowi `i` macierzy `data.matrix`.
W aplikacji aktywny zbiór jest dostępny jako `app.extensions["data_store"].get()`.
