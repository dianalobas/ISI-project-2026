// Widok „Dokumenty”: przeglądanie dokumentów przed i po czyszczeniu.

import { api } from "../api.js";
import { state } from "../state.js";
import { debounce, fmtInt, fmtNumber, html, plural, setHtml, showToast } from "../ui.js";

const PER_PAGE = 20;

export function render(container) {
  const summary = state.summary;
  if (!summary) {
    setHtml(
      container,
      html`
        <div class="card">
          <div class="empty-state">
            <i class="bi bi-file-earmark-text" aria-hidden="true"></i>
            <h2>Brak dokumentów do pokazania</h2>
            <p>Najpierw wczytaj i przetwórz zbiór danych — wtedy pojawi się tu lista dokumentów.</p>
            <a class="btn btn-primary" href="#/dataset">Wybierz zbiór danych</a>
          </div>
        </div>
      `,
    );
    return;
  }

  const query = { page: 1, q: "", category: "" };
  let requestId = 0;

  setHtml(
    container,
    html`
      <div class="view-header">
        <div>
          <h2>Dokumenty</h2>
          <p>Zbiór „${summary.dataset.name}” — treść oryginalna i po czyszczeniu. Kliknij wiersz, aby zobaczyć cały dokument.</p>
        </div>
      </div>

      <div class="toolbar">
        <div class="search">
          <i class="bi bi-search" aria-hidden="true"></i>
          <input class="form-control" type="search" id="doc-search" placeholder="Szukaj w tytule i treści" aria-label="Szukaj w tytule i treści">
        </div>
        ${summary.has_categories
          ? html`
              <select class="form-select" id="doc-category" aria-label="Kategoria">
                <option value="">Wszystkie kategorie</option>
                ${summary.categories.map(
                  (category) => html`<option value="${category.name}">${category.name} (${fmtInt(category.count)})</option>`,
                )}
              </select>
            `
          : ""}
        <span class="count" id="doc-count" aria-live="polite"></span>
      </div>

      <div class="card">
        <div class="table-responsive table-wrap" id="doc-table-wrap">
          <table class="table table-hover documents-table">
            <thead>
              <tr>
                <th>ID</th>
                <th>Dokument</th>
                ${summary.has_categories ? html`<th>Kategoria</th>` : ""}
                <th class="num">Słowa</th>
                <th class="num">Po czyszczeniu</th>
              </tr>
            </thead>
            <tbody id="doc-rows"></tbody>
          </table>
        </div>
        <div class="table-footer">
          <span class="info" id="doc-range"></span>
          <nav aria-label="Stronicowanie dokumentów">
            <ul class="pagination pagination-sm">
              <li class="page-item"><button class="page-link" type="button" id="doc-prev">Poprzednia</button></li>
              <li class="page-item disabled"><span class="page-link" id="doc-page"></span></li>
              <li class="page-item"><button class="page-link" type="button" id="doc-next">Następna</button></li>
            </ul>
          </nav>
        </div>
      </div>
    `,
  );

  const rows = container.querySelector("#doc-rows");
  const wrap = container.querySelector("#doc-table-wrap");
  const count = container.querySelector("#doc-count");
  const range = container.querySelector("#doc-range");
  const pageLabel = container.querySelector("#doc-page");
  const prev = container.querySelector("#doc-prev");
  const next = container.querySelector("#doc-next");
  const columns = summary.has_categories ? 5 : 4;

  const load = async () => {
    const current = ++requestId;
    wrap.classList.add("is-loading");
    try {
      const params = { page: query.page, per_page: PER_PAGE };
      if (query.q) params.q = query.q;
      if (query.category) params.category = query.category;
      const result = await api.documents(params);
      if (current !== requestId || !container.isConnected) return;
      renderRows(result);
    } catch (error) {
      if (current !== requestId || !container.isConnected) return;
      setHtml(rows, html`<tr><td colspan="${columns}" class="text-center text-secondary py-4">${error.message}</td></tr>`);
      showToast(error.message, "error");
    } finally {
      if (current === requestId) wrap.classList.remove("is-loading");
    }
  };

  const renderRows = (result) => {
    const { documents, total, page, pages, per_page: perPage } = result;
    count.textContent = `${fmtInt(total)} ${plural(total, "dokument", "dokumenty", "dokumentów")}`;

    if (documents.length === 0) {
      setHtml(
        rows,
        html`<tr><td colspan="${columns}" class="text-center text-secondary py-4">Żaden dokument nie pasuje do wyszukiwania.</td></tr>`,
      );
    } else {
      setHtml(
        rows,
        documents.map(
          (doc) => html`
            <tr tabindex="0" data-id="${doc.id}" aria-label="Pokaż dokument ${doc.id}">
              <td class="doc-id">${doc.id}</td>
              <td>
                ${doc.title ? html`<div class="doc-title">${doc.title}</div>` : ""}
                <div class="doc-snippet">${doc.snippet}</div>
                <div class="doc-clean">${doc.clean_snippet}</div>
              </td>
              ${summary.has_categories ? html`<td><span class="chip">${doc.category || "—"}</span></td>` : ""}
              <td class="num">${fmtInt(doc.n_words)}</td>
              <td class="num">${fmtInt(doc.n_tokens)}</td>
            </tr>
          `,
        ),
      );
    }

    const first = total === 0 ? 0 : (page - 1) * perPage + 1;
    const last = Math.min(page * perPage, total);
    range.textContent = total === 0 ? "" : `${fmtInt(first)}–${fmtInt(last)} z ${fmtInt(total)}`;
    pageLabel.textContent = `Strona ${fmtInt(page)} z ${fmtInt(pages)}`;
    prev.disabled = page <= 1;
    next.disabled = page >= pages;
    prev.parentElement.classList.toggle("disabled", prev.disabled);
    next.parentElement.classList.toggle("disabled", next.disabled);
  };

  // ---------- Zdarzenia ----------
  container.querySelector("#doc-search").addEventListener(
    "input",
    debounce((event) => {
      query.q = event.target.value.trim();
      query.page = 1;
      load();
    }),
  );

  container.querySelector("#doc-category")?.addEventListener("change", (event) => {
    query.category = event.target.value;
    query.page = 1;
    load();
  });

  prev.addEventListener("click", () => {
    query.page -= 1;
    load();
  });
  next.addEventListener("click", () => {
    query.page += 1;
    load();
  });

  rows.addEventListener("click", (event) => {
    const row = event.target.closest("tr[data-id]");
    if (row) openDocument(row.dataset.id);
  });
  rows.addEventListener("keydown", (event) => {
    if (event.key !== "Enter" && event.key !== " ") return;
    const row = event.target.closest("tr[data-id]");
    if (!row) return;
    event.preventDefault();
    openDocument(row.dataset.id);
  });

  load();
}

// ---------- Podgląd pojedynczego dokumentu ----------
async function openDocument(id) {
  const modalElement = document.getElementById("document-modal");
  const title = document.getElementById("document-modal-title");
  const body = document.getElementById("document-modal-body");

  title.textContent = "Dokument";
  setHtml(body, html`<div class="loading"><span class="spinner-border spinner-border-sm" aria-hidden="true"></span>Wczytywanie…</div>`);
  bootstrap.Modal.getOrCreateInstance(modalElement).show();

  try {
    const { document: doc } = await api.document(id);
    const maxWeight = Math.max(...doc.top_terms.map((term) => term.tfidf), 0);
    title.textContent = doc.title || `Dokument ${doc.id}`;
    setHtml(
      body,
      html`
        <div class="doc-meta">
          <span><i class="bi bi-hash" aria-hidden="true"></i>${doc.id}</span>
          ${doc.category ? html`<span><i class="bi bi-tag me-1" aria-hidden="true"></i>${doc.category}</span>` : ""}
          <span>${fmtInt(doc.n_words)} ${plural(doc.n_words, "słowo", "słowa", "słów")} → ${fmtInt(doc.n_tokens)} po czyszczeniu</span>
        </div>

        <div class="doc-section-title">Najważniejsze termy (TF-IDF)</div>
        <div class="bar-list">
          ${doc.top_terms.map(
            (term) => html`
              <div class="bar-row">
                <span class="bar-label">${term.term}</span>
                <div class="bar-track"><div class="bar-fill" style="width:${(term.tfidf / maxWeight) * 100}%"></div></div>
                <span class="bar-value">${fmtNumber(term.tfidf, 3)}</span>
              </div>
            `,
          )}
        </div>

        <div class="doc-section-title">Treść oryginalna</div>
        <div class="doc-text">${doc.text}</div>

        <div class="doc-section-title">Po czyszczeniu</div>
        <div class="doc-text is-clean">${doc.clean_text}</div>
      `,
    );
  } catch (error) {
    setHtml(body, html`<div class="alert alert-danger mb-0" role="alert">${error.message}</div>`);
  }
}
