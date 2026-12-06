import { api, getScenarios } from "../api.js";
import { escapeHtml, formatDate, formatRate } from "../format.js";
import { meter, setPage, statusBadge, templateLabel, view } from "../ui.js";

const HEADER = `
  <div class="page-head">
    <div>
      <h1>Kampaně</h1>
      <p>Přehled všech phishingových simulací a jejich výsledků.</p>
    </div>
    <a class="btn btn-primary" href="#/new">+ Nová kampaň</a>
  </div>`;

const EMPTY_STATE = `
  <div class="card empty">
    <h2>Zatím tu není žádná kampaň</h2>
    <p>Vytvořte první kampaň: vyberte šablonu e-mailu a příjemce.</p>
    <a class="btn btn-primary" href="#/new">Vytvořit kampaň</a>
  </div>`;

export async function renderList() {
  setPage("Kampaně", "list");
  const [campaigns, scenarios] = await Promise.all([api("/api/v1/campaigns"), getScenarios()]);

  if (campaigns.length === 0) {
    view.innerHTML = HEADER + EMPTY_STATE;
    return;
  }

  const rows = campaigns.map((campaign) => campaignRow(campaign, scenarios)).join("");

  view.innerHTML = `${HEADER}
    <div class="card table-wrap">
      <table>
        <thead>
          <tr>
            <th>Kampaň</th>
            <th>Vytvořeno</th>
            <th>Stav</th>
            <th class="num">Odesláno</th>
            <th class="num">Kliknulo</th>
            <th class="num">Míra prokliku</th>
          </tr>
        </thead>
        <tbody>${rows}</tbody>
      </table>
    </div>`;

  view.querySelectorAll("tr[data-href]").forEach((row) => {
    row.addEventListener("click", (event) => {
      if (!event.target.closest("a")) location.hash = row.dataset.href;
    });
  });
}

function campaignRow(campaign, scenarios) {
  const link = `#/campaign/${campaign.id}`;
  const rate = campaign.emails_sent ? formatRate(campaign.click_through_rate) : "—";

  return `
    <tr class="clickable" data-href="${link}">
      <td>
        <a class="cell-title" href="${link}">${escapeHtml(campaign.name)}</a>
        <span class="cell-sub">${escapeHtml(templateLabel(scenarios, campaign.file_path))}</span>
      </td>
      <td>${formatDate(campaign.created_at)}</td>
      <td>${statusBadge(campaign.total_recipients, campaign.emails_sent)}</td>
      <td class="num">${campaign.emails_sent} / ${campaign.total_recipients}</td>
      <td class="num">${campaign.total_clicks}</td>
      <td class="num">
        <div class="rate-cell">
          <span>${rate}</span>
          ${meter(campaign.click_through_rate)}
        </div>
      </td>
    </tr>`;
}
