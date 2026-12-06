import { escapeHtml, fileName, stripNote } from "./format.js";

export const view = document.querySelector("#view");

export function setPage(title, activeNav = null) {
  document.title = `${title} | MailPhish`;
  document.querySelectorAll("[data-nav]").forEach((link) => {
    if (link.dataset.nav === activeNav) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  });
}

export function alertBox(type, message) {
  return `<div class="alert alert-${type}">${escapeHtml(message)}</div>`;
}

export function statusBadge(total, sent) {
  if (sent === 0) return badge("draft", "Neodesláno");
  if (sent < total) return badge("partial", "Částečně odesláno");
  return badge("sent", "Odesláno");
}

export function badge(type, label) {
  return `<span class="badge badge-${type}">${escapeHtml(label)}</span>`;
}

export function meter(percent) {
  return `<div class="meter" aria-hidden="true"><span style="width:${Math.min(percent, 100)}%"></span></div>`;
}

export function templateLabel(scenarios, filePath) {
  const scenario = scenarios.get(filePath);
  return scenario ? stripNote(scenario.brand_impersonated) : fileName(filePath);
}
