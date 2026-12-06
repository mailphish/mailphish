const HTML_ESCAPES = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };

export function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (char) => HTML_ESCAPES[char]);
}

// The API returns UTC timestamps, sometimes without a timezone suffix.
export function parseDate(iso) {
  const hasZone = /[zZ]|[+-]\d\d:?\d\d$/.test(iso);
  return new Date(hasZone ? iso : `${iso}Z`);
}

const dateFormat = new Intl.DateTimeFormat("cs-CZ", { dateStyle: "medium", timeStyle: "short" });

export function formatDate(iso) {
  return iso ? dateFormat.format(parseDate(iso)) : "—";
}

export function formatRate(rate) {
  return `${rate.toLocaleString("cs-CZ", { maximumFractionDigits: 1 })} %`;
}

// Czech plural forms: 1 → one, 2–4 → few, otherwise many.
export function plural(count, one, few, many) {
  if (count === 1) return `${count} ${one}`;
  if (count >= 2 && count <= 4) return `${count} ${few}`;
  return `${count} ${many}`;
}

// Removes the template author's note in parentheses, e.g. "DHL (fake)" → "DHL".
export function stripNote(text) {
  return text.replace(/\s*\(.*\)\s*$/s, "").trim();
}

export function fileName(path) {
  return path.split("/").pop();
}
