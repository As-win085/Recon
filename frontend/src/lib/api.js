const API_BASE_URL = (
  import.meta.env.VITE_API_URL || "http://localhost:8000"
).replace(/\/$/, "");

const TOKEN_STORAGE_KEY = "recon_access_token";

function getAuthToken() {
  try {
    return (
      window.localStorage.getItem(TOKEN_STORAGE_KEY) ||
      import.meta.env.VITE_API_TOKEN ||
      null
    );
  } catch {
    return import.meta.env.VITE_API_TOKEN || null;
  }
}

export function setAuthToken(token) {
  try {
    if (token) {
      window.localStorage.setItem(TOKEN_STORAGE_KEY, token);
    } else {
      window.localStorage.removeItem(TOKEN_STORAGE_KEY);
    }
  } catch {
    // Storage may be unavailable (private mode); requests will be anonymous.
  }
}

async function request(path, options = {}) {
  const token = getAuthToken();
  const headers = {
    "Content-Type": "application/json",
    ...options.headers,
  };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers,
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

const post = (path, body) =>
  request(path, {
    method: "POST",
    body: body === undefined ? undefined : JSON.stringify(body),
  });

export const reconApi = {
  health: () => request("/ready"),

  chat: (message, actor = "demo-user") =>
    post("/api/assistant/chat", { message, actor }),

  evaluate: (message, actor = "demo-user") =>
    post("/api/guardrails/evaluate", { message, actor }),

  getAudit: (limit = 50) =>
    request(`/api/guardrails/audit?limit=${limit}`),

  getDocuments: () => request("/api/knowledge/documents"),

  searchPolicies: (query, top_k = 5) =>
    post("/api/knowledge/search", { query, top_k }),

  // ── Policy lifecycle ────────────────────────────────────────────────────
  listPolicies: () => request("/api/policies"),

  getPolicy: (policyId) => request(`/api/policies/${policyId}`),

  createPolicy: (policyData) => post("/api/policies", policyData),

  editPolicy: (policyId, updates) =>
    request(`/api/policies/${policyId}`, {
      method: "PATCH",
      body: JSON.stringify(updates),
    }),

  archivePolicy: (policyId) => post(`/api/policies/${policyId}/archive`),

  createPolicyVersion: (policyId, versionData) =>
    post(`/api/policies/${policyId}/versions`, versionData),

  listPolicyVersions: (policyId) =>
    request(`/api/policies/${policyId}/versions`),

  publishPolicy: (policyId, versionNumber) =>
    post(`/api/policies/${policyId}/publish`, {
      version_number: Number(versionNumber),
    }),

  listPolicyAudit: (policyId) =>
    request(`/api/policies/${policyId}/audit`),

  // ── Assignments ─────────────────────────────────────────────────────────
  assignPolicy: (policyId, assignmentData) =>
    post(`/api/policies/${policyId}/assignments`, assignmentData),

  listPolicyAssignments: (policyId) =>
    request(`/api/policies/${policyId}/assignments`),

  deactivateAssignment: (policyId, assignmentId) =>
    post(
      `/api/policies/${policyId}/assignments/${assignmentId}/deactivate`,
    ),

  // ── Exceptions ──────────────────────────────────────────────────────────
  createPolicyException: (policyId, exceptionData) =>
    post(`/api/policies/${policyId}/exceptions`, exceptionData),

  listPolicyExceptions: (policyId) =>
    request(`/api/policies/${policyId}/exceptions`),

  approvePolicyException: (exceptionId) =>
    post(`/api/policies/exceptions/${exceptionId}/approve`),

  rejectPolicyException: (exceptionId) =>
    post(`/api/policies/exceptions/${exceptionId}/reject`),

  revokePolicyException: (exceptionId) =>
    post(`/api/policies/exceptions/${exceptionId}/revoke`),
};
