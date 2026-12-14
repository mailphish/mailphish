import { api } from "./js/api.js";
import { alertBox, view } from "./js/ui.js";
import { renderDetail } from "./js/pages/detail.js";
import { renderList } from "./js/pages/list.js";
import { renderNew } from "./js/pages/new.js";
import { renderLogin } from "./js/pages/login.js";

let cleanupPage = null;

async function route() {
  cleanupPage?.();
  cleanupPage = null;

  const hash = location.hash || "#/";
  const campaignId = hash.match(/^#\/campaign\/(\d+)$/)?.[1];

  try {
    await api("/api/auth/me");
    document.querySelector("#logout-btn").hidden = false;
    if (hash === "#/new") await renderNew();
    else if (campaignId) cleanupPage = await renderDetail(Number(campaignId));
    else await renderList();
  } catch (error) {
    if (error.status === 401) {
      document.querySelector("#logout-btn").hidden = true;
      renderLogin(route);
      return;
    }
    view.innerHTML = `${alertBox("error", error.message)}
      <a class="btn btn-secondary" href="#/">Zpět na kampaně</a>`;
  }
  window.scrollTo(0, 0);
}

window.addEventListener("hashchange", route);
document.querySelector("#logout-btn").addEventListener("click", async () => {
  try {
    await api("/api/auth/logout", { method: "POST" });
    location.reload();
  } catch (error) {
    view.innerHTML = alertBox("error", error.message);
  }
});
route();
