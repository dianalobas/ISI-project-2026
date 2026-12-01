// Widok „Zbiór danych”: wybór lub wgranie zbioru, parametry czyszczenia i TF-IDF,
// uruchomienie przetwarzania.

import { api } from "../api.js";
import { NGRAM_LABELS, STOP_WORDS_LABELS, state } from "../state.js";
import { fmtBytes, fmtInt, html, plural, setHtml, showToast } from "../ui.js";

const SOURCE_LABELS = { builtin: "z projektu", upload: "wgrany" };

const countDocuments = (count) => `${fmtInt(count)} ${plural(count, "dokument", "dokumenty", "dokumentów")}`;

export function render(container, { onProcessed }) {
  if (!state.selectedDataset || !state.datasets.some((dataset) => dataset.id === state.selectedDataset)) {
    const preferred = [state.summary?.dataset.id, state.defaultDataset].find((id) =>
      state.datasets.some((dataset) => dataset.id === id),
    );
    state.selectedDataset = preferred ?? state.datasets[0]?.id ?? null;
  }
  if (!state.params) {
    state.params = { ...(state.summary?.params ?? state.defaults ?? {}) };
  }

  setHtml(
    container,
    html`
      <div class="view-header">
        <div>
          <h2>Zbiór danych</h2>
          <p>Wybierz zbiór dokumentów, ustaw parametry i uruchom przetwarzanie.</p>
        </div>
      </div>

      <div class="row g-3">
        <div class="col-lg-7">
          <div class="card">
            <div class="card-body">
              <div class="card-heading">
                <h3>Dostępne zbiory</h3>
                <span class="hint">pliki CSV i JSON</span>
              </div>
              <div class="dataset-list" id="dataset-list" role="radiogroup" aria-label="Dostępne zbiory"></div>

              <div class="card-heading mt-4"><h3>Własny zbiór</h3></div>
              <input class="visually-hidden" type="file" id="dataset-file" accept=".csv,.json">
              <label class="dropzone" id="dropzone" for="dataset-file">
                <i class="bi bi-cloud-arrow-up" aria-hidden="true"></i>
                <span><strong>Wybierz plik</strong> albo przeciągnij go tutaj</span>
                <span class="form-text">CSV lub JSON w kodowaniu UTF-8, do 20 MB</span>
              </label>
              <p class="form-text mt-2 mb-0">
                Wymagana kolumna z treścią: <code>text</code>. Opcjonalne:
                <code>title</code>, <code>category</code>, <code>id</code>.
              </p>
            </div>
          </div>
        </div>

        <div class="col-lg-5">
          <form class="card" id="params-form" novalidate>
            <div class="card-body">
              <div class="card-heading"><h3>Parametry przetwarzania</h3></div>

              <div class="mb-3">
                <label class="form-label" for="p-stop-words">Lista stop words</label>
                <select class="form-select" id="p-stop-words" name="stop_words">
                  ${Object.entries(STOP_WORDS_LABELS).map(
                    ([value, label]) => html`<option value="${value}">${label}</option>`,
                  )}
                </select>
                <div class="form-text">Najczęstsze słowa języka, które nie niosą tematu (np. „the”, „and”).</div>
              </div>

              <div class="row g-3 mb-3">
                <div class="col-6">
                  <label class="form-label" for="p-min-token">Min. długość słowa</label>
                  <input class="form-control" type="number" id="p-min-token" name="min_token_length" min="1" max="10" step="1" required>
                </div>
                <div class="col-6">
                  <label class="form-label" for="p-max-features">Maks. liczba termów</label>
                  <input class="form-control" type="number" id="p-max-features" name="max_features" min="10" max="50000" step="10" required>
                </div>
              </div>

              <div class="mb-3">
                <label class="form-label" for="p-min-df">Min. liczba dokumentów z termem (min_df)</label>
                <input class="form-control" type="number" id="p-min-df" name="min_df" min="1" max="1000" step="1" required>
                <div class="form-text">Termy występujące w mniejszej liczbie dokumentów są pomijane.</div>
              </div>

              <div class="mb-3">
                <label class="form-label" for="p-max-df">Maks. udział dokumentów z termem (max_df)</label>
                <div class="range-row">
                  <input class="form-range" type="range" id="p-max-df" name="max_df" min="0.1" max="1" step="0.05">
                  <output id="p-max-df-value" for="p-max-df"></output>
                </div>
                <div class="form-text">Termy obecne w większej części dokumentów są pomijane jako zbyt ogólne.</div>
              </div>

              <div class="mb-4">
                <label class="form-label" for="p-ngram">N-gramy</label>
                <select class="form-select" id="p-ngram" name="ngram_max">
                  ${Object.entries(NGRAM_LABELS).map(
                    ([value, label]) => html`<option value="${value}">${label}</option>`,
                  )}
                </select>
              </div>

              <div class="alert alert-danger d-none" id="process-error" role="alert"></div>

              <div class="d-flex flex-wrap gap-2">
                <button class="btn btn-primary" type="submit" id="process-button">
                  <span class="spinner-border spinner-border-sm me-1 d-none" id="process-spinner" aria-hidden="true"></span>
                  <span id="process-label">Wczytaj i przetwórz</span>
                </button>
                <button class="btn btn-outline-secondary" type="button" id="reset-button">Przywróć domyślne</button>
              </div>
            </div>
          </form>
        </div>
      </div>
    `,
  );

  const form = container.querySelector("#params-form");
  const list = container.querySelector("#dataset-list");
  const fileInput = container.querySelector("#dataset-file");
  const dropzone = container.querySelector("#dropzone");
  const errorBox = container.querySelector("#process-error");
  const maxDfOutput = container.querySelector("#p-max-df-value");

  // ---------- Lista zbiorów ----------
  const renderList = () => {
    if (state.datasets.length === 0) {
      setHtml(list, html`<p class="text-secondary mb-0">Brak zbiorów na serwerze. Wgraj własny plik poniżej.</p>`);
      return;
    }
    const activeId = state.summary?.dataset.id;
    setHtml(
      list,
      state.datasets.map((dataset) => {
        const selected = dataset.id === state.selectedDataset;
        return html`
          <button
            type="button"
            class="dataset-option ${selected ? "is-selected" : ""}"
            role="radio"
            aria-checked="${selected ? "true" : "false"}"
            data-id="${dataset.id}"
          >
            <span class="radio" aria-hidden="true"></span>
            <span>
              <span class="name d-block">${dataset.name}</span>
              <span class="meta">${fmtBytes(dataset.size_bytes)} · ${SOURCE_LABELS[dataset.source] ?? dataset.source}</span>
            </span>
            <span class="tags">
              ${dataset.id === activeId ? html`<span class="tag tag-active">wczytany</span>` : ""}
              <span class="tag">${dataset.format}</span>
            </span>
          </button>
        `;
      }),
    );
  };

  list.addEventListener("click", (event) => {
    const option = event.target.closest(".dataset-option");
    if (!option) return;
    state.selectedDataset = option.dataset.id;
    renderList();
    list.querySelector(".is-selected")?.focus();
  });

  // ---------- Formularz parametrów ----------
  const fillForm = (params) => {
    for (const [name, value] of Object.entries(params)) {
      const field = form.elements.namedItem(name);
      if (field) field.value = value;
    }
    updateMaxDf();
  };

  const readForm = () => ({
    stop_words: form.elements.stop_words.value,
    min_token_length: Number(form.elements.min_token_length.value),
    max_features: Number(form.elements.max_features.value),
    min_df: Number(form.elements.min_df.value),
    max_df: Number(form.elements.max_df.value),
    ngram_max: Number(form.elements.ngram_max.value),
  });

  const updateMaxDf = () => {
    maxDfOutput.textContent = `${Math.round(Number(form.elements.max_df.value) * 100)}%`;
  };

  form.addEventListener("input", () => {
    updateMaxDf();
    state.params = readForm();
  });

  container.querySelector("#reset-button").addEventListener("click", () => {
    state.params = { ...(state.defaults ?? {}) };
    fillForm(state.params);
    form.classList.remove("was-validated");
    showError(null);
  });

  const showError = (message) => {
    errorBox.textContent = message ?? "";
    errorBox.classList.toggle("d-none", !message);
  };

  const setBusy = (busy) => {
    container.querySelector("#process-button").disabled = busy;
    container.querySelector("#process-spinner").classList.toggle("d-none", !busy);
    container.querySelector("#process-label").textContent = busy ? "Przetwarzanie…" : "Wczytaj i przetwórz";
  };

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    showError(null);
    if (!state.selectedDataset) {
      showError("Najpierw wybierz zbiór danych z listy albo wgraj własny plik.");
      return;
    }
    if (!form.checkValidity()) {
      form.classList.add("was-validated");
      return;
    }

    setBusy(true);
    try {
      const { summary } = await api.process(state.selectedDataset, readForm());
      state.summary = summary;
      state.params = { ...summary.params };
      showToast(`Przetworzono zbiór „${summary.dataset.name}”: ${countDocuments(summary.counts.documents)}.`, "success");
      onProcessed();
    } catch (error) {
      if (!container.isConnected) {
        showToast(error.message, "error");
        return;
      }
      showError(error.message);
      setBusy(false);
    }
  });

  // ---------- Wgrywanie pliku ----------
  const upload = async (file) => {
    if (!file) return;
    if (!/\.(csv|json)$/i.test(file.name)) {
      showToast("Dozwolone są tylko pliki CSV i JSON.", "error");
      return;
    }
    dropzone.classList.add("is-dragover");
    try {
      const { dataset } = await api.uploadDataset(file);
      const { datasets } = await api.datasets();
      state.datasets = datasets;
      state.selectedDataset = dataset.id;
      showToast(`Wgrano zbiór „${dataset.name}” (${countDocuments(dataset.n_documents)}).`, "success");
      if (container.isConnected) renderList();
    } catch (error) {
      showToast(error.message, "error");
    } finally {
      dropzone.classList.remove("is-dragover");
      fileInput.value = "";
    }
  };

  fileInput.addEventListener("change", () => upload(fileInput.files[0]));
  for (const type of ["dragenter", "dragover"]) {
    dropzone.addEventListener(type, (event) => {
      event.preventDefault();
      dropzone.classList.add("is-dragover");
    });
  }
  dropzone.addEventListener("dragleave", () => dropzone.classList.remove("is-dragover"));
  dropzone.addEventListener("drop", (event) => {
    event.preventDefault();
    dropzone.classList.remove("is-dragover");
    upload(event.dataTransfer?.files?.[0]);
  });

  renderList();
  fillForm(state.params);
}
