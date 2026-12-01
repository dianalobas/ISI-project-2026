// Punkt startowy interfejsu: nawigacja między widokami, motyw, stan połączenia.

import { api } from "./api.js";
import { state } from "./state.js";
import { html, initChartTooltip, setHtml, showToast } from "./ui.js";
import * as dashboard from "./views/dashboard.js";
import * as dataset from "./views/dataset.js";
import * as documents from "./views/documents.js";

const ROUTES = {
  dashboard: { title: "Dashboard", view: dashboard },
  dataset: { title: "Zbiór danych", view: dataset },
  documents: { title: "Dokumenty", view: documents },
};
const DEFAULT_ROUTE = "dashboard";

const viewElement = document.getElementById("view");
const titleElement = document.getElementById("page-title");

function currentRoute() {
  const name = window.location.hash.replace(/^#\/?/, "");
  return ROUTES[name] ? name : DEFAULT_ROUTE;
}

function renderRoute() {
  const name = currentRoute();
  const route = ROUTES[name];

  titleElement.textContent = route.title;
  document.title = `${route.title} · Trzy klastry, jeden zwycięzca`;
  for (const link of document.querySelectorAll("[data-route]")) {
    const active = link.dataset.route === name;
    link.classList.toggle("is-active", active);
    if (active) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }

  // Na wąskich ekranach menu jest wysuwane — po wyborze pozycji chowamy je
  const sidebar = document.getElementById("sidebar");
  if (sidebar.classList.contains("show")) bootstrap.Offcanvas.getInstance(sidebar)?.hide();

  updateActiveDataset();
  route.view.render(viewElement, {
    onProcessed: () => {
      updateActiveDataset();
      window.location.hash = "#/dashboard";
    },
  });
  // Bootstrap włącza płynne przewijanie; po zmianie widoku wracamy na górę od razu
  window.scrollTo({ top: 0, left: 0, behavior: "instant" });
}

function updateActiveDataset() {
  const pill = document.getElementById("active-dataset");
  pill.hidden = !state.summary;
  if (state.summary) {
    document.getElementById("active-dataset-name").textContent = state.summary.dataset.name;
    pill.title = `Wczytany zbiór: ${state.summary.dataset.id}`;
  }
}

// ---------- Motyw jasny / ciemny ----------
function initTheme() {
  const button = document.getElementById("theme-toggle");
  const icon = button.querySelector(".bi");
  const apply = (theme) => {
    document.documentElement.setAttribute("data-bs-theme", theme);
    icon.className = `bi ${theme === "dark" ? "bi-sun" : "bi-moon-stars"}`;
  };
  apply(document.documentElement.getAttribute("data-bs-theme") ?? "light");
  button.addEventListener("click", () => {
    const next = document.documentElement.getAttribute("data-bs-theme") === "dark" ? "light" : "dark";
    localStorage.setItem("theme", next);
    apply(next);
  });
}

// ---------- Stan połączenia z backendem ----------
function setApiStatus(ok) {
  state.apiOk = ok;
  document.getElementById("api-status-dot").className = `status-dot ${ok ? "is-ok" : "is-error"}`;
  document.getElementById("api-status-text").textContent = ok ? "Serwer połączony" : "Brak połączenia z serwerem";
}

async function loadInitialData() {
  try {
    await api.health();
    setApiStatus(true);
  } catch {
    setApiStatus(false);
    return;
  }

  try {
    const result = await api.datasets();
    state.datasets = result.datasets;
    state.defaultDataset = result.default;
    state.defaults = result.defaults;
    // Backend pamięta ostatnio przetworzony zbiór — po odświeżeniu strony wracamy do niego
    if (result.active) {
      state.summary = (await api.summary()).summary;
    }
  } catch (error) {
    showToast(error.message, "error");
  }
}

async function init() {
  initTheme();
  initChartTooltip();
  setHtml(
    viewElement,
    html`<div class="loading"><span class="spinner-border spinner-border-sm" aria-hidden="true"></span>Wczytywanie…</div>`,
  );

  await loadInitialData();

  if (state.apiOk === false) {
    setHtml(
      viewElement,
      html`
        <div class="card">
          <div class="empty-state">
            <i class="bi bi-plug" aria-hidden="true"></i>
            <h2>Brak połączenia z serwerem</h2>
            <p>Uruchom backend poleceniem <code>python run.py</code> i odśwież stronę.</p>
            <button class="btn btn-primary" type="button" id="retry-button">Spróbuj ponownie</button>
          </div>
        </div>
      `,
    );
    document.getElementById("retry-button").addEventListener("click", () => window.location.reload());
    return;
  }

  window.addEventListener("hashchange", renderRoute);
  renderRoute();
}

init();
