// Komunikacja z backendem (Flask). Wszystkie adresy zaczynają się od /api,
// odpowiedzi są w formacie JSON, a błędy mają postać {"error": {"code", "message"}}.

export class ApiError extends Error {
  constructor(message, status, code) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
  }
}

async function request(path, options = {}) {
  let response;
  try {
    response = await fetch(`/api${path}`, options);
  } catch {
    throw new ApiError("Brak połączenia z serwerem. Sprawdź, czy backend jest uruchomiony.", 0, "network");
  }

  let payload = null;
  try {
    payload = await response.json();
  } catch {
    // odpowiedź bez treści JSON — obsłużona niżej na podstawie statusu
  }

  if (!response.ok) {
    throw new ApiError(
      payload?.error?.message ?? `Błąd serwera (${response.status}).`,
      response.status,
      payload?.error?.code ?? "unknown",
    );
  }
  return payload;
}

export const api = {
  health: () => request("/health"),

  datasets: () => request("/datasets"),

  uploadDataset(file) {
    const form = new FormData();
    form.append("file", file);
    return request("/datasets", { method: "POST", body: form });
  },

  process: (datasetId, params) =>
    request(`/datasets/${encodeURIComponent(datasetId)}/process`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(params ?? {}),
    }),

  summary: () => request("/summary"),

  documents: (query = {}) => request(`/documents?${new URLSearchParams(query)}`),

  document: (id) => request(`/documents/${encodeURIComponent(id)}`),
};
