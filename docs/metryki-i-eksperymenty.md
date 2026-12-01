# Metryki jakości i sposób prowadzenia eksperymentów

Dokument etapu 1: opis metryk, ustalony sposób oceny klasteryzacji i plan eksperymentów.
Implementacja metryk należy do etapu 2, analiza stabilności do etapu 4.

## 1. Metryki

Wszystkie trzy są metrykami **wewnętrznymi** — oceniają podział tylko na podstawie danych
i etykiet klastrów, bez znajomości prawdziwych kategorii.

### Silhouette Score

Dla dokumentu *i*:

- *a(i)* — średnia odległość do pozostałych dokumentów z jego klastra,
- *b(i)* — średnia odległość do dokumentów z najbliższego innego klastra,
- *s(i) = (b(i) − a(i)) / max(a(i), b(i))*.

Wynik to średnia *s(i)* po wszystkich dokumentach.

| | |
|---|---|
| Zakres | od −1 do 1 |
| Lepiej | **wyżej** |
| Interpretacja | blisko 1 — klastry zwarte i dobrze rozdzielone; około 0 — klastry nachodzą na siebie; poniżej 0 — dokumenty częściej leżą bliżej obcego klastra niż własnego |
| scikit-learn | `silhouette_score(X, labels, metric="cosine")` — przyjmuje macierz rzadką |
| Koszt | porównuje każdy dokument z każdym: O(n²) |

### Davies-Bouldin Index

Dla każdego klastra liczy się jego „rozrzut” (średnia odległość dokumentów od centroidu),
a dla każdej pary klastrów stosunek sumy rozrzutów do odległości między centroidami.
Wynik to średnia, po wszystkich klastrach, z najgorszego (największego) takiego stosunku.

| | |
|---|---|
| Zakres | od 0 w górę, bez ograniczenia |
| Lepiej | **niżej** |
| Interpretacja | mała wartość — klastry zwarte i daleko od siebie |
| scikit-learn | `davies_bouldin_score(X, labels)` — tylko odległość euklidesowa, **wymaga macierzy gęstej** |

### Calinski-Harabasz Index (opcjonalnie)

Stosunek rozproszenia między klastrami do rozproszenia wewnątrz klastrów, przeskalowany
liczbą dokumentów i klastrów.

| | |
|---|---|
| Zakres | od 0 w górę, bez ograniczenia |
| Lepiej | **wyżej** |
| scikit-learn | `calinski_harabasz_score(X, labels)` — odległość euklidesowa, **wymaga macierzy gęstej** |

Wartości Davies-Bouldin i Calinski-Harabasz nie mają stałej skali — nadają się do
porównywania podziałów **tego samego zbioru**, nie do oceny w oderwaniu od niego.

## 2. Sposób oceny klasteryzacji

1. **Te same dane dla wszystkich algorytmów.** K-Means, DBSCAN i Agglomerative dostają
   tę samą macierz TF-IDF: `process_dataset(...).matrix` (opis w `docs/api.md`).
2. **Metryki liczone na tej samej macierzy**, na której działał algorytm — nie na
   rzucie 2D używanym do wykresów.
3. **Odległość.** Wiersze macierzy mają długość 1, więc
   *odległość euklidesowa² = 2 × odległość kosinusowa*. Obie odległości ustawiają
   dokumenty w tej samej kolejności, dlatego Silhouette liczymy z `metric="cosine"`,
   a Davies-Bouldin i Calinski-Harabasz (tylko euklidesowe) pozostają z nim spójne.
4. **Macierz gęsta** dla Davies-Bouldin i Calinski-Harabasz: `X.toarray()`
   (1000 × 5000 liczb to ok. 40 MB — bez problemu).
5. **Szum z DBSCAN.** Etykieta `-1` oznacza szum, a nie klaster. scikit-learn potraktowałby
   ją jak zwykły klaster, więc przed liczeniem metryk dokumenty z etykietą `-1` trzeba
   odfiltrować. Zawsze raportujemy obok metryk **liczbę i udział dokumentów uznanych za szum**.
6. **Kiedy metryki nie da się policzyć.** Wszystkie trzy wymagają od 2 do *n − 1* klastrów
   (po odrzuceniu szumu). W pozostałych przypadkach scikit-learn zgłasza `ValueError` —
   funkcja oceniająca ma wtedy zwrócić `None` i powód, a nie przerywać działania:

   | Sytuacja | Typowa przyczyna |
   |---|---|
   | 0 klastrów — sam szum | DBSCAN ze zbyt małym `eps` |
   | 1 klaster | DBSCAN ze zbyt dużym `eps` |
   | tyle klastrów, ile dokumentów | `k` równe liczbie dokumentów |

7. **Dodatkowa kontrola (poza wymaganiami).** Zbiór ma prawdziwe kategorie, więc podział
   można porównać z nimi miarą Adjusted Rand Index (`adjusted_rand_score`). To sprawdzian
   poprawności, a nie kryterium wyboru zwycięzcy.

Proponowany interfejs funkcji z etapu 2:

```python
evaluate_clustering(X, labels) -> {
    "n_clusters": 5, "n_noise": 0, "noise_share": 0.0,
    "silhouette": 0.016, "davies_bouldin": 9.76, "calinski_harabasz": 5.0,
    "reason": None,   # tekst, gdy metryk nie da się policzyć
}
```

## 3. Czego się spodziewać — pomiar wstępny

Orientacyjne wyniki na wspólnym zbiorze (1000 dokumentów, domyślne parametry TF-IDF),
policzone jednorazowo w scikit-learn, żeby sprawdzić przyjęty sposób oceny:

| Podział | Klastry | Szum | Silhouette | Davies-Bouldin | Calinski-Harabasz |
|---|---|---|---|---|---|
| Prawdziwe kategorie | 5 | — | 0,014 | 10,53 | 4,4 |
| K-Means, k = 5 | 5 | 0 | 0,016 | 9,76 | 5,0 |
| Agglomerative (ward), k = 5 | 5 | 0 | 0,015 | 9,34 | 5,1 |
| DBSCAN, eps = 0,7, min_samples = 5 | 3 | 972 | 0,313 | 1,76 | 4,3 |
| DBSCAN, eps = 0,8, min_samples = 5 | 18 | 826 | 0,132 | 2,84 | 2,9 |
| DBSCAN, eps = 0,9, min_samples = 5 | 1 | 27 | — | — | — |

Wnioski dla dalszych etapów:

- **Niskie Silhouette to tutaj norma.** W przestrzeni 5000 wymiarów wszystkie dokumenty
  są od siebie niemal jednakowo daleko, więc nawet prawdziwe kategorie dają ok. 0,014.
  Liczą się różnice między algorytmami, nie wartość bezwzględna.
- **DBSCAN jest bardzo czuły na `eps`.** Odległość kosinusowa do 5. najbliższego sąsiada
  mieści się dla większości dokumentów w wąskim przedziale 0,83–0,92. Poniżej tego zakresu
  prawie wszystko jest szumem, powyżej — wszystko zlewa się w jeden klaster. `eps` trzeba
  dobierać z wykresu k-odległości i zmieniać małymi krokami (np. co 0,01).
- **Metryki DBSCAN nie są wprost porównywalne z pozostałymi.** Przy eps = 0,7 DBSCAN ma
  najlepsze Silhouette w tabeli, ale ocenia tylko 28 z 1000 dokumentów. Dlatego porównanie
  musi uwzględniać udział szumu (pkt 2.5).
- **Wariant do rozważenia w etapie 3:** redukcja wymiarów (`TruncatedSVD`, np. do 100
  składowych, z ponowną normalizacją) przed klasteryzacją. W pomiarze wstępnym podniosła
  Silhouette K-Means z 0,016 do 0,069. Jeśli ją przyjmiemy, to dla wszystkich algorytmów naraz.

## 4. Sposób prowadzenia eksperymentów

**Powtarzalność**

- Zbiór i parametry przetwarzania są stałe w obrębie eksperymentu i zapisywane z wynikami.
- Algorytmy losowe (K-Means) dostają jawne ziarno `random_state`; ziarno podstawowe: 42.
- Każdy przebieg zapisuje parametry, ziarno, liczbę dokumentów i czas działania.

**Siatki parametrów (punkt wyjścia dla etapu 2)**

| Algorytm | Parametry |
|---|---|
| K-Means | `n_clusters` ∈ {3, 4, 5, 6, 8}, `n_init` = 10 |
| DBSCAN | `metric` = `cosine`, `eps` z zakresu wyznaczonego wykresem k-odległości (krok 0,01), `min_samples` ∈ {3, 5, 10} |
| Agglomerative | `n_clusters` jak dla K-Means, `linkage` ∈ {`ward`, `average`, `complete`} |

**Pięć eksperymentów stabilności (etap 4)**

| Nr | Co badamy | Co się zmienia | Co pozostaje stałe |
|---|---|---|---|
| 1 | Losowa inicjalizacja | ziarno K-Means: 5 różnych wartości | dane, parametry |
| 2 | Liczba klastrów | `n_clusters` dla K-Means i Agglomerative | dane, ziarno |
| 3 | Parametry DBSCAN | `eps` i `min_samples` | dane |
| 4 | Losowy wybór dokumentów | 5 losowań po 80% dokumentów (bez zwracania) | parametry |
| 5 | Parametry TF-IDF | `max_features`, `min_df`, `max_df` | algorytmy i ich parametry |

Dla każdego eksperymentu i algorytmu liczymy **średnią i odchylenie standardowe** każdej
metryki oraz liczby klastrów i udziału szumu. Mniejsze odchylenie = stabilniejszy algorytm.
Zgodność samych podziałów między przebiegami mierzymy Adjusted Rand Index na dokumentach
wspólnych dla obu przebiegów.

**Format wyników (CSV)** — jeden wiersz na przebieg:

```
experiment,algorithm,params,seed,n_documents,n_clusters,n_noise,silhouette,davies_bouldin,calinski_harabasz,runtime_ms
```

`params` to parametry algorytmu zapisane jako JSON; niepoliczalna metryka to puste pole.

## 5. Dane testowe

| Dane | Gdzie | Do czego |
|---|---|---|
| Wspólny zbiór: 1000 dokumentów, 5 kategorii po 200 | `data/20newsgroups_subset.csv` | wszystkie eksperymenty |
| Mini zbiór: 30 dokumentów, 3 wyraźne tematy | `data/przyklad_mini.json` | szybkie testy; oczekiwany wynik jest oczywisty |
| Syntetyczne skupiska: 120 punktów w 3 grupach | fixture `blobs` w `tests/conftest.py` | testy metryk — dla prawdziwych etykiet Silhouette wysokie, Davies-Bouldin niskie |
| Błędne i brzegowe pliki | tworzone w testach (`tmp_path`) | odporność wczytywania |

Przypadki testowe: `docs/przypadki-testowe.md`.
