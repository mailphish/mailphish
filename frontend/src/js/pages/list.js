import { api, renderScenario } from "../api.js";
import { escapeHtml, formatDate, formatRate } from "../format.js";
import { meter, setPage, statusBadge, view } from "../ui.js";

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
  setPage("Kampaně");
  const campaigns = await api("/api/v1/campaigns");

  if (campaigns.length === 0) {
    view.innerHTML = HEADER + EMPTY_STATE;
    return;
  }

  const emails = await sentEmails(campaigns);
  const rows = campaigns.map((campaign) => campaignRow(campaign, emails.get(campaign.file_path))).join("");

  view.innerHTML = `${HEADER}
    <div class="card table-wrap">
      <table>
        <thead>
          <tr>
            <th>Kampaň</th>
            <th>Odeslaný e-mail</th>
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

// The email as recipients see it: subject and sender name, rendered once per template.
async function sentEmails(campaigns) {
  const paths = [...new Set(campaigns.map((campaign) => campaign.file_path))];
  const entries = await Promise.all(paths.map((path) =>
    renderScenario(path).then(
      (email) => [path, { subject: email.subject, sender: email.sender.split("<")[0].trim() }],
      () => [path, null],
    )));
  return new Map(entries);
}

function emailCell(email) {
  if (!email) return `<td class="muted">—</td>`;
  return `
      <td class="cell-email">
        <span class="cell-subject">${escapeHtml(email.subject)}</span>
        <span class="cell-sub">Od: ${escapeHtml(email.sender)}</span>
      </td>`;
}

function campaignRow(campaign, email) {
  const link = `#/campaign/${campaign.id}`;
  const rate = campaign.emails_sent ? formatRate(campaign.click_through_rate) : "—";

  return `
    <tr class="clickable" data-href="${link}">
      <td>
        <a class="cell-title" href="${link}">${escapeHtml(campaign.name)}</a>
      </td>${emailCell(email)}
      <td class="nowrap">${formatDate(campaign.created_at)}</td>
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
