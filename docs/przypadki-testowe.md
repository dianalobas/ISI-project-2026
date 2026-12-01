# Przypadki testowe — etap 1

Testy automatyczne uruchamia się poleceniem `python -m pytest` z katalogu głównego projektu.
Kolumna „Test” podaje plik w katalogu `tests/`.

## Wczytywanie danych

| ID | Przypadek | Oczekiwany wynik | Test |
|---|---|---|---|
| W1 | CSV z kolumnami `id`, `title`, `text`, `category` | 4 dokumenty, kolumny w standardowym układzie | `test_data_loader.py` |
| W2 | JSON — lista obiektów bez `id` i `category` | identyfikatory nadane automatycznie, pusta kategoria | `test_data_loader.py` |
| W3 | JSON z listą pod kluczem `documents` | 30 dokumentów, po 10 w każdej z 3 kategorii | `test_data_loader.py` |
| W4 | JSON Lines (jeden obiekt w linii) | dokumenty wczytane w kolejności linii | `test_data_loader.py` |
| W5 | CSV ze średnikiem i polskimi nazwami kolumn (`Tresc`, `Tytul`) | kolumny rozpoznane poprawnie | `test_data_loader.py` |
| W6 | Powtórzone identyfikatory | identyfikatory zastąpione unikalnymi | `test_data_loader.py` |
| W7 | Dokument z pustą treścią | pominięty; liczba wierszy pliku zachowana w `n_loaded` | `test_data_loader.py` |
| W8 | Brak kolumny z treścią | błąd z czytelnym komunikatem | `test_data_loader.py` |
| W9 | Plik pusty, sam nagłówek, same puste treści | błąd | `test_data_loader.py` |
| W10 | Niepoprawny JSON, JSON niebędący listą obiektów | błąd | `test_data_loader.py` |
| W11 | Nieobsługiwane rozszerzenie, nieistniejący plik | błąd | `test_data_loader.py` |

## Czyszczenie tekstu

| ID | Przypadek | Oczekiwany wynik | Test |
|---|---|---|---|
| C1 | Wielkie litery, interpunkcja, cyfry | małe litery, same słowa | `test_preprocessing.py` |
| C2 | Adres URL, e-mail, znaczniki HTML | usunięte w całości | `test_preprocessing.py` |
| C3 | Skróty z apostrofem (`don't`) | złączone (`dont`) i usunięte jako stop words | `test_preprocessing.py` |
| C4 | Polskie znaki | zachowane | `test_preprocessing.py` |
| C5 | Pusty tekst, same cyfry, wartość niebędąca tekstem | pusty wynik, bez błędu | `test_preprocessing.py` |
| C6 | Stop words angielskie i polskie | usunięte | `test_preprocessing.py` |
| C7 | Minimalna długość słowa | krótsze słowa usunięte | `test_preprocessing.py` |
| C8 | Nieznana lista stop words | błąd | `test_preprocessing.py` |
| C9 | Lista dokumentów | ta sama długość i kolejność wyniku | `test_preprocessing.py` |

## TF-IDF i potok przetwarzania

| ID | Przypadek | Oczekiwany wynik | Test |
|---|---|---|---|
| T1 | 4 dokumenty, 9 różnych słów | macierz 4 × 9, słownik = zbiór słów | `test_pipeline.py` |
| T2 | Normalizacja | każdy wiersz macierzy ma długość 1 | `test_pipeline.py` |
| T3 | Słowo rzadkie i słowo obecne wszędzie | rzadkie ma większą wagę | `test_pipeline.py` |
| T4 | `min_df`, `max_df`, `max_features` | słownik ograniczony zgodnie z parametrem | `test_pipeline.py` |
| T5 | Bigramy (`ngram_max` = 2) | pary słów w słowniku | `test_pipeline.py` |
| T6 | Dwa uruchomienia na tych samych danych | identyczne macierze | `test_pipeline.py` |
| T7 | Pusty słownik (brak dokumentów, puste teksty, za wysokie `min_df`) | błąd z czytelnym komunikatem | `test_pipeline.py` |
| T8 | Parametry spoza zakresu, złego typu, nieznane | błąd walidacji | `test_pipeline.py` |
| P1 | Mini zbiór przez cały potok | 30 dokumentów, spójne wymiary, brak stop words w słowniku | `test_pipeline.py` |
| P2 | Podobieństwo dokumentów | średnie podobieństwo w obrębie tematu ponad 5× większe niż między tematami | `test_pipeline.py` |
| P3 | Dokumenty bez słów po czyszczeniu lub spoza słownika | odrzucone i policzone w `removed` | `test_pipeline.py` |
| P4 | Podsumowanie zbioru | daje się zapisać jako JSON, liczby spójne | `test_pipeline.py` |
| P5 | Zbiór bez kategorii | `has_categories` = false | `test_pipeline.py` |

## API

| ID | Przypadek | Oczekiwany wynik | Test |
|---|---|---|---|
| A1 | `GET /api/health` | `200`, `{"status": "ok"}` | `test_api.py` |
| A2 | `GET /` i pliki JavaScript | strona aplikacji, poprawny typ MIME | `test_api.py` |
| A3 | Lista zbiorów | zbiory z katalogu danych, `active` = null | `test_api.py` |
| A4 | Podsumowanie i dokumenty przed przetworzeniem | `404 no_active_dataset` | `test_api.py` |
| A5 | Przetworzenie zbioru | podsumowanie; zbiór staje się aktywny | `test_api.py` |
| A6 | Przetworzenie bez treści żądania | użyte parametry domyślne | `test_api.py` |
| A7 | Nieistniejący zbiór, złe parametry, zły JSON, pusty słownik | `404`, `400`, `400`, `422` | `test_api.py` |
| A8 | Identyfikator zbioru wskazujący poza katalog danych | odrzucony | `test_api.py` |
| A9 | Stronicowanie dokumentów | poprawna liczba stron i wierszy; złe wartości → `400` | `test_api.py` |
| A10 | Filtr kategorii i wyszukiwanie | tylko pasujące dokumenty | `test_api.py` |
| A11 | Pojedynczy dokument | pełna treść i termy; nieznany → `404` | `test_api.py` |
| A12 | Wgranie poprawnego pliku | `201`, zbiór na liście, daje się przetworzyć | `test_api.py` |
| A13 | Wgranie pliku o nazwie istniejącego zbioru | zapisany pod nową nazwą, bez nadpisania | `test_api.py` |
| A14 | Wgranie złego pliku | `400`; plik nie zostaje na serwerze | `test_api.py` |

## Interfejs — sprawdzenie ręczne

| ID | Kroki | Oczekiwany wynik |
|---|---|---|
| U1 | Otwórz aplikację bez przetworzonego zbioru | komunikat „Nie wczytano jeszcze zbioru dokumentów” i przycisk wyboru zbioru |
| U2 | Zbiór danych → „Wczytaj i przetwórz” | przejście na Dashboard: 1000 dokumentów, 5 kategorii, 5000 termów |
| U3 | Odśwież stronę | Dashboard nadal pokazuje przetworzony zbiór |
| U4 | Ustaw `min_df` = 500 i przetwórz | komunikat błędu pod formularzem, bez przejścia na Dashboard |
| U5 | Przeciągnij własny plik CSV na pole wgrywania | zbiór pojawia się na liście i jest zaznaczony |
| U6 | Dokumenty → wpisz frazę, wybierz kategorię | lista i licznik zawężają się; stronicowanie działa |
| U7 | Dokumenty → kliknij wiersz | okno z pełną treścią, treścią po czyszczeniu i termami TF-IDF |
| U8 | Zwęź okno poniżej 992 px | menu chowa się pod przyciskiem; brak poziomego przewijania strony |
| U9 | Przełącz motyw jasny / ciemny | wszystkie widoki czytelne w obu motywach; wybór pamiętany po odświeżeniu |
| U10 | Przy otwartej aplikacji zatrzymaj serwer i kliknij „Wczytaj i przetwórz” | komunikat „Brak połączenia z serwerem…” pod formularzem; po ponownym uruchomieniu serwera przetwarzanie działa |
