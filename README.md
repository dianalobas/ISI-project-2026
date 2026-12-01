### Trzy klastry, jeden zwycięzca

Porównanie algorytmów K-Means, DBSCAN i Agglomerative Clustering na wspólnym zbiorze tekstów.

**Stan projektu: etap 1 z 4** — przygotowanie danych i podstawy aplikacji. Aplikacja wczytuje
zbiór dokumentów, czyści teksty, zamienia je na wektory TF-IDF i pokazuje podstawowe
informacje o zbiorze. Algorytmy klasteryzacji i metryki to etap 2.

## Uruchomienie

Wymagany Python 3.11 lub nowszy. Polecenia dla Windows (PowerShell), z katalogu projektu:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python run.py
```

Aplikacja działa pod adresem <http://127.0.0.1:5000>. Na Linuksie i macOS zamiast
`.venv\Scripts\python` należy użyć `.venv/bin/python`.

Interfejs pobiera Bootstrap i ikony z sieci (CDN), więc przy pierwszym otwarciu potrzebny
jest dostęp do internetu.

## Testy

```powershell
.venv\Scripts\python -m pytest
```

## Jak korzystać

1. **Zbiór danych** — wybierz zbiór z listy albo wgraj własny plik CSV / JSON, ustaw
   parametry i kliknij „Wczytaj i przetwórz”.
2. **Dashboard** — liczba dokumentów, kategorie, rozmiar słownika TF-IDF, najważniejsze
   termy i rozkład długości dokumentów.
3. **Dokumenty** — przegląd dokumentów przed i po czyszczeniu, wyszukiwanie, podgląd
   pojedynczego dokumentu z jego termami TF-IDF.

## Zbiory danych

| Plik | Opis |
|---|---|
| `data/20newsgroups_subset.csv` | Wspólny zbiór projektu: 1000 wiadomości z 5 grup dyskusyjnych zbioru 20 Newsgroups (po 200 z każdej): `comp.graphics`, `rec.sport.hockey`, `sci.med`, `sci.space`, `talk.politics.mideast`. Teksty po angielsku, bez nagłówków, stopek i cytatów. |
| `data/przyklad_mini.json` | 30 krótkich dokumentów w 3 tematach — do testów i szybkich prób. |

Zbiór główny można odtworzyć poleceniem `python scripts/prepare_dataset.py`
(scikit-learn pobiera wtedy archiwum 20 Newsgroups, ok. 14 MB).

Własny plik musi mieć kolumnę z treścią (`text`); opcjonalne są `title`, `category`, `id`.
Kategoria służy tylko do opisu zbioru — algorytmy klasteryzacji jej nie widzą.

## Struktura projektu

```
backend/
  app.py            API we Flasku i serwowanie frontendu
  config.py         ścieżki i ustawienia
  data_loader.py    wczytywanie CSV / JSON
  preprocessing.py  czyszczenie tekstu, stop words
  vectorizer.py     TF-IDF
  pipeline.py       cały potok: plik → przetworzone dane dla algorytmów
frontend/
  index.html        układ aplikacji, menu boczne
  css/style.css     wygląd
  js/               app.js (nawigacja), api.js (komunikacja), views/ (widoki)
data/               zbiory dokumentów
scripts/            przygotowanie zbioru 20 Newsgroups
tests/              testy automatyczne (pytest)
docs/
  api.md                      komunikacja frontend ↔ backend
  metryki-i-eksperymenty.md   metryki, sposób oceny, plan eksperymentów
  przypadki-testowe.md        przypadki testowe etapu 1
run.py              uruchomienie serwera
```

## Zespół

- **Yevhen** — backend i algorytmy
- **Mykhailo** — frontend i dashboard
- **Diana** — metryki, testowanie i raport
