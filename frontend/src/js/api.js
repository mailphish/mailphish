export const SENDER_NAME = "MailPhish Training";

export function debriefUrl(filePath) {
  return `/exercise/demo?${new URLSearchParams({ file_path: filePath })}`;
}

export async function api(path, { method = "GET", body } = {}) {
  const response = await fetch(path, {
    method,
    headers: body ? { "Content-Type": "application/json" } : {},
    body: body ? JSON.stringify(body) : undefined,
  });

  if (response.status === 204) return null;

  const data = await response.json().catch(() => null);
  if (!response.ok) {
    if (response.status === 401 && !path.startsWith("/api/auth/")) location.reload();
    const error = new Error(errorMessage(response.status, data));
    error.status = response.status;
    throw error;
  }
  return data;
}

function errorMessage(status, data) {
  const detail = data?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail.map((d) => String(d.msg).replace(/^Value error, /, "")).join(" ");
  }
  return `Chyba serveru (HTTP ${status}).`;
}

let scenarioCache;

// Email templates keyed by file path, loaded once per page load.
export async function getScenarios() {
  if (!scenarioCache) {
    const list = await api("/api/v1/scenarios");
    scenarioCache = new Map(list.map((scenario) => [scenario.file_path, scenario]));
  }
  return scenarioCache;
}

export function renderScenario(filePath, extra = {}) {
  return api("/api/v1/scenarios/render", {
    method: "POST",
    body: { file_path: filePath, sender_display_name: SENDER_NAME, ...extra },
  });
}
