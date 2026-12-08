const API_BASE_URL = (
  import.meta.env.VITE_API_URL || "http://localhost:8000"
).replace(/\/$/, "");

async function request(path, options = {}) {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...options.headers,
    },
  });

  const contentType = response.headers.get("content-type") || "";
  const data = contentType.includes("application/json")
    ? await response.json()
    : await response.text();

  if (!response.ok) {
    const message =
      typeof data === "object" && data !== null
        ? data.detail || data.message
        : data;

    throw new Error(message || `Request failed (${response.status})`);
  }

  return data;
}

export const reconApi = {
  health: () => request("/ready"),

  chat: (message, actor = "demo-user") =>
    request("/api/assistant/chat", {
      method: "POST",
      body: JSON.stringify({ message, actor }),
    }),

  evaluate: (message, actor = "demo-user") =>
    request("/api/guardrails/evaluate", {
      method: "POST",
      body: JSON.stringify({ message, actor }),
    }),

  getAudit: (limit = 50) =>
    request(`/api/guardrails/audit?limit=${limit}`),

  getDocuments: () =>
    request("/api/knowledge/documents"),

  searchPolicies: (query, top_k = 5) =>
    request("/api/knowledge/search", {
      method: "POST",
      body: JSON.stringify({ query, top_k }),
    }),
};
