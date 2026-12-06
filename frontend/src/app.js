import { api } from "./js/api.js";
import { alertBox, view } from "./js/ui.js";
import { renderDetail } from "./js/pages/detail.js";
import { renderList } from "./js/pages/list.js";
import { renderNew } from "./js/pages/new.js";

let cleanupPage = null;

async function route() {
  cleanupPage?.();
  cleanupPage = null;

  const hash = location.hash || "#/";
  const campaignId = hash.match(/^#\/campaign\/(\d+)$/)?.[1];

  try {
    if (hash === "#/new") await renderNew();
    else if (campaignId) cleanupPage = await renderDetail(Number(campaignId));
    else await renderList();
  } catch (error) {
    view.innerHTML = `${alertBox("error", error.message)}
      <a class="btn btn-secondary" href="#/">Zpět na kampaně</a>`;
  }
  window.scrollTo(0, 0);
}

async function checkBackend() {
  const status = document.querySelector("#api-status");
  try {
    const { status: health } = await api("/api/health");
    const ok = health === "ok";
    status.textContent = ok ? "Backend připojen" : "Neočekávaný stav";
    status.classList.add(ok ? "ok" : "err");
  } catch {
    status.textContent = "Backend nedostupný";
    status.classList.add("err");
  }
}

window.addEventListener("hashchange", route);
route();
checkBackend();
