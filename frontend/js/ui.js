// Wspólne narzędzia interfejsu: bezpieczne szablony HTML, formatowanie liczb,
// powiadomienia i dymek nad wykresami.

// ---------- Szablony HTML ----------
// html`...` zabezpiecza (escapuje) każdą wstawianą wartość, więc tekst dokumentów
// ani nazwy plików nie mogą wstrzyknąć znaczników. Wynik innego html`...` oraz
// tablice takich wyników są wstawiane bez zmian.

class SafeHtml {
  constructor(value) {
    this.value = value;
  }
  toString() {
    return this.value;
  }
}

const ESCAPES = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };

export function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, (char) => ESCAPES[char]);
}

function renderValue(value) {
  if (value === null || value === undefined || value === false) return "";
  if (value instanceof SafeHtml) return value.value;
  if (Array.isArray(value)) return value.map(renderValue).join("");
  return escapeHtml(value);
}

export function html(strings, ...values) {
  let out = strings[0];
  values.forEach((value, i) => {
    out += renderValue(value) + strings[i + 1];
  });
  return new SafeHtml(out);
}

export function setHtml(element, content) {
  element.innerHTML = renderValue(content);
}

// ---------- Formatowanie ----------
const intFormat = new Intl.NumberFormat("pl-PL", { maximumFractionDigits: 0 });

export const fmtInt = (value) => intFormat.format(value);

export const fmtNumber = (value, digits = 1) =>
  new Intl.NumberFormat("pl-PL", { minimumFractionDigits: digits, maximumFractionDigits: digits }).format(value);

export const fmtPercent = (fraction, digits = 1) =>
  new Intl.NumberFormat("pl-PL", { style: "percent", minimumFractionDigits: digits, maximumFractionDigits: digits }).format(fraction);

export function fmtBytes(bytes) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${fmtNumber(bytes / 1024, 0)} KB`;
  return `${fmtNumber(bytes / (1024 * 1024), 1)} MB`;
}

export function fmtTime(iso) {
  const date = new Date(iso);
  return Number.isNaN(date.getTime())
    ? ""
    : date.toLocaleTimeString("pl-PL", { hour: "2-digit", minute: "2-digit" });
}

/** Odmiana rzeczownika przez liczby: plural(5, "dokument", "dokumenty", "dokumentów"). */
export function plural(count, one, few, many) {
  const n = Math.abs(count);
  if (n === 1) return one;
  const lastDigit = n % 10;
  const lastTwo = n % 100;
  if (lastDigit >= 2 && lastDigit <= 4 && (lastTwo < 12 || lastTwo > 14)) return few;
  return many;
}

export function debounce(fn, delay = 300) {
  let timer;
  return (...args) => {
    clearTimeout(timer);
    timer = setTimeout(() => fn(...args), delay);
  };
}

// ---------- Powiadomienia ----------
const TOAST_ICONS = {
  success: "bi-check-circle-fill text-success",
  error: "bi-exclamation-triangle-fill text-danger",
  info: "bi-info-circle-fill text-primary",
};

export function showToast(message, type = "info") {
  const container = document.getElementById("toasts");
  const element = document.createElement("div");
  element.className = "toast align-items-center";
  element.setAttribute("role", type === "error" ? "alert" : "status");
  setHtml(
    element,
    html`<div class="d-flex">
      <div class="toast-body d-flex gap-2">
        <i class="bi ${TOAST_ICONS[type] ?? TOAST_ICONS.info}" aria-hidden="true"></i>
        <span>${message}</span>
      </div>
      <button type="button" class="btn-close me-2 m-auto" data-bs-dismiss="toast" aria-label="Zamknij"></button>
    </div>`,
  );
  container.appendChild(element);
  const toast = new bootstrap.Toast(element, { delay: type === "error" ? 7000 : 4000 });
  element.addEventListener("hidden.bs.toast", () => element.remove());
  toast.show();
}

// ---------- Dymek nad elementami wykresów ----------
// Element z atrybutami data-tip-title / data-tip-text pokazuje dymek po najechaniu
// myszą lub po ustawieniu na nim fokusu klawiatury.

export function initChartTooltip() {
  const tooltip = document.getElementById("chart-tooltip");
  let current = null;

  const place = (x, y) => {
    const margin = 12;
    const { width, height } = tooltip.getBoundingClientRect();
    let left = x + 14;
    let top = y + 16;
    if (left + width + margin > window.innerWidth) left = x - width - 14;
    if (top + height + margin > window.innerHeight) top = y - height - 12;
    tooltip.style.left = `${Math.max(margin, left)}px`;
    tooltip.style.top = `${Math.max(margin, top)}px`;
  };

  const show = (target, x, y) => {
    if (target !== current) {
      current = target;
      setHtml(tooltip, html`<strong>${target.dataset.tipTitle}</strong>${target.dataset.tipText}`);
      tooltip.hidden = false;
    }
    place(x, y);
  };

  const hide = () => {
    current = null;
    tooltip.hidden = true;
  };

  document.addEventListener("mousemove", (event) => {
    const target = event.target.closest?.("[data-tip-title]");
    if (target) show(target, event.clientX, event.clientY);
    else if (current) hide();
  });
  document.addEventListener("focusin", (event) => {
    const target = event.target.closest?.("[data-tip-title]");
    if (!target) return;
    const box = target.getBoundingClientRect();
    show(target, box.left + box.width / 2, box.top + box.height / 2);
  });
  document.addEventListener("focusout", hide);
  window.addEventListener("scroll", hide, true);
  window.addEventListener("hashchange", hide);
}
