// Widok „Dashboard”: podstawowe informacje o wczytanym i przetworzonym zbiorze.

import { NGRAM_LABELS, STOP_WORDS_LABELS, state } from "../state.js";
import { fmtInt, fmtNumber, fmtPercent, fmtTime, html, plural, setHtml } from "../ui.js";

const TOP_TERMS_SHOWN = 15;

export function render(container) {
  const summary = state.summary;
  if (!summary) {
    setHtml(container, emptyState());
    return;
  }

  setHtml(
    container,
    html`
      <div class="view-header">
        <div>
          <h2>${summary.dataset.name}</h2>
          <p>
            Przetworzono o ${fmtTime(summary.processed_at)} ·
            czas przetwarzania ${fmtInt(Math.round(summary.processing_time_ms))} ms
          </p>
        </div>
        <a class="btn btn-outline-secondary" href="#/dataset">
          <i class="bi bi-sliders me-1" aria-hidden="true"></i>Zmień zbiór lub parametry
        </a>
      </div>

      ${steps(summary)} ${statTiles(summary)}

      <div class="row g-3">
        <div class="col-xl-7">${categoriesCard(summary)}</div>
        <div class="col-xl-5">${termsCard(summary)}</div>
        <div class="col-xl-7">${histogramCard(summary)}</div>
        <div class="col-xl-5">${paramsCard(summary)}</div>
      </div>
    `,
  );
}

function emptyState() {
  return html`
    <div class="card">
      <div class="empty-state">
        <i class="bi bi-database-add" aria-hidden="true"></i>
        <h2>Nie wczytano jeszcze zbioru dokumentów</h2>
        <p>
          Wybierz zbiór tekstów, a aplikacja oczyści dokumenty, zamieni je na wektory TF-IDF
          i pokaże tutaj podstawowe informacje o zbiorze.
        </p>
        <a class="btn btn-primary" href="#/dataset">Wybierz zbiór danych</a>
      </div>
    </div>
  `;
}

// ---------- Kroki przetwarzania ----------
function steps(summary) {
  const { counts, lengths, tfidf, params, dataset } = summary;
  const format = dataset.id.split(".").pop().toUpperCase();
  const removed = counts.removed
    ? ` · odrzucono ${fmtInt(counts.removed)}`
    : "";

  const items = [
    {
      icon: "bi-file-earmark-arrow-up",
      title: "Wczytanie",
      text: `${fmtInt(counts.loaded)} ${plural(counts.loaded, "dokument", "dokumenty", "dokumentów")} z pliku ${format}`,
    },
    {
      icon: "bi-eraser",
      title: "Czyszczenie tekstu",
      text: `średnio ${fmtInt(Math.round(lengths.words.mean))} → ${fmtInt(Math.round(lengths.tokens.mean))} słów w dokumencie${removed}`,
    },
    {
      icon: "bi-grid-3x3",
      title: "Wektoryzacja TF-IDF",
      text: `macierz ${fmtInt(tfidf.shape[0])} × ${fmtInt(tfidf.shape[1])}, stop words: ${STOP_WORDS_LABELS[params.stop_words] ?? params.stop_words}`,
    },
    {
      icon: "bi-diagram-3",
      title: "Klasteryzacja",
      text: "K-Means, DBSCAN i Agglomerative — w etapie 2",
      pending: true,
    },
  ];

  return html`
    <ol class="steps list-unstyled" aria-label="Etapy przetwarzania zbioru">
      ${items.map(
        (item) => html`
          <li class="step ${item.pending ? "is-pending" : ""}">
            <span class="step-icon">
              <i class="bi ${item.pending ? item.icon : "bi-check-lg"}" aria-hidden="true"></i>
            </span>
            <div>
              <div class="step-title">${item.title}</div>
              <div class="step-text">${item.text}</div>
            </div>
          </li>
        `,
      )}
    </ol>
  `;
}

// ---------- Kafelki z liczbami ----------
function statTiles(summary) {
  const { counts, tfidf, has_categories: hasCategories } = summary;
  const tiles = [
    {
      label: "Dokumenty w analizie",
      value: fmtInt(counts.documents),
      note: counts.removed
        ? `z ${fmtInt(counts.loaded)} wczytanych, ${fmtInt(counts.removed)} bez treści po czyszczeniu`
        : "wszystkie wczytane dokumenty",
    },
    {
      label: "Kategorie w zbiorze",
      value: hasCategories ? fmtInt(counts.categories) : "—",
      note: hasCategories ? "etykiety referencyjne, niewidoczne dla algorytmów" : "zbiór bez etykiet kategorii",
    },
    {
      label: "Termy w słowniku TF-IDF",
      value: fmtInt(tfidf.n_features),
      note: `średnio ${fmtNumber(tfidf.avg_terms_per_document, 1)} różnych termów w dokumencie`,
    },
    {
      label: "Wypełnienie macierzy",
      value: fmtPercent(tfidf.density, 2),
      note: `${fmtInt(tfidf.nnz)} niezerowych wartości`,
    },
  ];

  return html`
    <div class="stat-grid">
      ${tiles.map(
        (tile) => html`
          <div class="stat-tile">
            <div class="stat-label">${tile.label}</div>
            <div class="stat-value">${tile.value}</div>
            <div class="stat-note">${tile.note}</div>
          </div>
        `,
      )}
    </div>
  `;
}

// ---------- Kategorie ----------
function categoriesCard(summary) {
  if (!summary.has_categories) {
    return html`
      <div class="card h-100">
        <div class="card-body">
          <div class="card-heading"><h3>Kategorie dokumentów</h3></div>
          <p class="text-secondary mb-0">
            Zbiór nie zawiera kolumny z kategoriami. Nie jest ona potrzebna do klasteryzacji —
            służy tylko do opisu zbioru i późniejszej oceny wyników.
          </p>
        </div>
      </div>
    `;
  }

  const max = Math.max(...summary.categories.map((category) => category.count));
  return html`
    <div class="card h-100">
      <div class="card-body is-heading">
        <div class="card-heading">
          <h3>Kategorie dokumentów</h3>
          <span class="hint">termy o najwyższym średnim TF-IDF w kategorii</span>
        </div>
      </div>
      <div class="table-responsive">
        <table class="table category-table">
          <thead>
            <tr><th>Kategoria</th><th>Dokumenty</th><th>Najważniejsze termy</th></tr>
          </thead>
          <tbody>
            ${summary.categories.map(
              (category) => html`
                <tr>
                  <td class="category-name" title="${category.name}">${category.name}</td>
                  <td>
                    <div
                      class="category-bar"
                      data-tip-title="${category.name}"
                      data-tip-text="${fmtInt(category.count)} ${plural(category.count, "dokument", "dokumenty", "dokumentów")} · ${fmtPercent(category.share, 1)} zbioru"
                    >
                      <div class="bar-track"><div class="bar-fill" style="width:${(category.count / max) * 100}%"></div></div>
                      <span class="bar-value">${fmtInt(category.count)}</span>
                    </div>
                  </td>
                  <td>
                    <div class="chips">
                      ${(category.top_terms ?? []).map((term) => html`<span class="chip">${term}</span>`)}
                    </div>
                  </td>
                </tr>
              `,
            )}
          </tbody>
        </table>
      </div>
    </div>
  `;
}

// ---------- Najważniejsze termy ----------
function termsCard(summary) {
  const terms = summary.top_terms.slice(0, TOP_TERMS_SHOWN);
  const max = Math.max(...terms.map((term) => term.mean_tfidf));
  const documents = summary.counts.documents;

  return html`
    <div class="card h-100">
      <div class="card-body">
        <div class="card-heading">
          <h3>Najważniejsze termy w zbiorze</h3>
          <span class="hint">średni TF-IDF</span>
        </div>
        <div class="bar-list">
          ${terms.map(
            (term) => html`
              <div
                class="bar-row"
                data-tip-title="${term.term}"
                data-tip-text="średni TF-IDF ${fmtNumber(term.mean_tfidf, 4)} · występuje w ${fmtInt(term.doc_freq)} dok. (${fmtPercent(term.doc_freq / documents, 1)})"
              >
                <span class="bar-label">${term.term}</span>
                <div class="bar-track"><div class="bar-fill" style="width:${(term.mean_tfidf / max) * 100}%"></div></div>
                <span class="bar-value">${fmtNumber(term.mean_tfidf, 3)}</span>
              </div>
            `,
          )}
        </div>
      </div>
    </div>
  `;
}

// ---------- Histogram długości dokumentów ----------
function niceStep(rough) {
  if (rough <= 1) return 1;
  const power = 10 ** Math.floor(Math.log10(rough));
  const fraction = rough / power;
  const nice = fraction <= 1 ? 1 : fraction <= 2 ? 2 : fraction <= 5 ? 5 : 10;
  return nice * power;
}

function histogramCard(summary) {
  const bins = summary.lengths.histogram;
  const tokens = summary.lengths.tokens;
  const step = niceStep(Math.max(...bins.map((bin) => bin.count)) / 4);
  const top = step * 4;
  const ticks = [0, 1, 2, 3, 4].map((i) => i * step);
  const tickWidth = fmtInt(top).length;

  const rangeText = (bin) => (bin.to === null ? `${bin.from} i więcej słów` : `${bin.label} słów`);

  return html`
    <div class="card h-100">
      <div class="card-body">
        <div class="card-heading">
          <h3>Długość dokumentów po czyszczeniu</h3>
          <span class="hint">mediana ${fmtInt(Math.round(tokens.median))} słów · od ${fmtInt(tokens.min)} do ${fmtInt(tokens.max)}</span>
        </div>
        <div class="histogram" role="img" aria-label="Histogram liczby słów w dokumentach po czyszczeniu">
          <div class="histogram-y" style="width:${tickWidth}ch" aria-hidden="true">
            ${ticks.map((tick, i) => html`<span style="bottom:${i * 25}%">${fmtInt(tick)}</span>`)}
          </div>
          <div class="histogram-plot">
            ${bins.map(
              (bin) => html`
                <div
                  class="histogram-col"
                  tabindex="0"
                  data-tip-title="${rangeText(bin)}"
                  data-tip-text="${fmtInt(bin.count)} ${plural(bin.count, "dokument", "dokumenty", "dokumentów")}"
                >
                  <div class="histogram-bar" style="height:${(bin.count / top) * 100}%"></div>
                </div>
              `,
            )}
          </div>
          <div class="histogram-x" aria-hidden="true">${bins.map((bin) => html`<span>${bin.label}</span>`)}</div>
          <div class="histogram-caption">liczba słów w dokumencie</div>
        </div>
        <!-- Te same dane w postaci tabeli dla czytników ekranu (div, bo sama tabela nie daje się ukryć przez .visually-hidden) -->
        <div class="visually-hidden">
          <table>
            <caption>Liczba dokumentów według liczby słów po czyszczeniu</caption>
            <thead><tr><th>Liczba słów</th><th>Liczba dokumentów</th></tr></thead>
            <tbody>
              ${bins.map((bin) => html`<tr><td>${bin.label}</td><td>${bin.count}</td></tr>`)}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  `;
}

// ---------- Użyte parametry ----------
function paramsCard(summary) {
  const { params } = summary;
  const rows = [
    ["Lista stop words", STOP_WORDS_LABELS[params.stop_words] ?? params.stop_words],
    ["Minimalna długość słowa", `${params.min_token_length} ${plural(params.min_token_length, "znak", "znaki", "znaków")}`],
    ["Maksymalna liczba termów", fmtInt(params.max_features)],
    ["Min. liczba dokumentów z termem (min_df)", fmtInt(params.min_df)],
    ["Maks. udział dokumentów z termem (max_df)", fmtPercent(params.max_df, 0)],
    ["N-gramy", NGRAM_LABELS[params.ngram_max] ?? params.ngram_max],
  ];

  return html`
    <div class="card h-100">
      <div class="card-body">
        <div class="card-heading"><h3>Parametry przetwarzania</h3></div>
        <dl class="kv">
          ${rows.map(([label, value]) => html`<dt>${label}</dt><dd>${value}</dd>`)}
        </dl>
      </div>
    </div>
  `;
}
