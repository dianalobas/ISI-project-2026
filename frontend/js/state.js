// Stan aplikacji współdzielony między widokami.

export const state = {
  apiOk: null,          // true / false po sprawdzeniu połączenia z backendem
  datasets: [],         // zbiory dostępne na serwerze
  defaultDataset: null, // zbiór proponowany domyślnie
  defaults: null,       // domyślne parametry przetwarzania (z backendu)
  selectedDataset: null, // zbiór zaznaczony w widoku „Zbiór danych”
  params: null,         // parametry ustawione w formularzu
  summary: null,        // podsumowanie ostatnio przetworzonego zbioru
};

export const STOP_WORDS_LABELS = {
  english: "angielskie",
  polish: "polskie",
  none: "brak (nie usuwaj)",
};

export const NGRAM_LABELS = {
  1: "pojedyncze słowa",
  2: "słowa i pary słów",
  3: "słowa, pary i trójki słów",
};
