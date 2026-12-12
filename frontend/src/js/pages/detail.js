import { api, debriefUrl, getScenarios, renderScenario } from "../api.js";
import { escapeHtml, fileName, formatDate, formatRate, parseDate, plural } from "../format.js";
import { alertBox, badge, meter, setPage, statusBadge, templateLabel, view } from "../ui.js";

const REFRESH_INTERVAL_MS = 10_000;

// Renders the campaign detail and returns a function that stops auto-refresh.
export async function renderDetail(id) {
  const scenarios = await getScenarios();
  let notice = "";
  let subject = null;

  async function draw() {
    const [campaign, summary] = await Promise.all([
      api(`/api/v1/campaigns/${id}`),
      api(`/api/v1/campaigns/${id}/summary`),
    ]);
    const scenario = scenarios.get(campaign.file_path);

    // Fill merge fields in the subject once, the same way the send loop does.
    if (subject === null) {
      subject = scenario?.subject ?? "—";
      if (subject.includes("{{")) {
        subject = await renderScenario(campaign.file_path).then((email) => email.subject, () => subject);
      }
    }

    setPage(campaign.name);
    view.innerHTML = pageHtml({ campaign, summary, scenario, scenarios, subject, notice });
    bindActions(campaign, summary);
  }

  function bindActions(campaign, summary) {
    const pending = summary.total_recipients - summary.emails_sent;

    view.querySelector("#send-btn")?.addEventListener("click", async (event) => {
      const question = `Odeslat simulační e-mail ${plural(pending, "příjemci", "příjemcům", "příjemcům")}?`;
      if (!confirm(question)) return;

      const button = event.currentTarget;
      button.disabled = true;
      button.textContent = "Odesílám…";
      notice = await sendEmails();
      await draw();
    });

    view.querySelector("#delete-btn").addEventListener("click", async () => {
      const question = `Opravdu smazat kampaň „${campaign.name}“ včetně všech výsledků? Tuto akci nelze vrátit.`;
      if (!confirm(question)) return;

      try {
        await api(`/api/v1/campaigns/${id}`, { method: "DELETE" });
        location.hash = "#/";
      } catch (error) {
        notice = alertBox("error", error.message);
        await draw();
      }
    });
  }

  async function sendEmails() {
    try {
      const result = await api(`/api/v1/campaigns/${id}/send`, { method: "POST" });
      if (!result.failed) {
        return alertBox("ok", `Odesláno ${plural(result.sent, "e-mail", "e-maily", "e-mailů")}.`);
      }
      const failed = result.failures.map((failure) => failure.email).join(", ");
      return alertBox("warn", `Odesláno: ${result.sent}. Nepodařilo se odeslat: ${failed}. Zkuste to znovu.`);
    } catch (error) {
      return alertBox("error", error.message);
    }
  }

  await draw();

  // Refresh while the page is open so new clicks show up without reloading.
  const timer = setInterval(() => {
    if (document.visibilityState === "visible") draw().catch(() => {});
  }, REFRESH_INTERVAL_MS);

  return () => clearInterval(timer);
}

function pageHtml({ campaign, summary, scenario, scenarios, subject, notice }) {
  const pending = summary.total_recipients - summary.emails_sent;
  const recipients = [...campaign.recipients].sort((a, b) => a.email.localeCompare(b.email));
  const clicked = recipients
    .filter((recipient) => recipient.sent && recipient.clicked)
    .sort((a, b) => parseDate(a.clicked_at) - parseDate(b.clicked_at));

  const hasClicks = summary.total_clicks > 0;
  const danger = hasClicks ? "danger" : "";
  const rate = summary.emails_sent ? formatRate(summary.click_through_rate) : "—";
  const category = scenario ? ` · ${escapeHtml(scenario.category)}` : "";
  const sendButton = pending > 0
    ? `<button class="btn btn-primary" id="send-btn">Odeslat e-maily (${pending})</button>`
    : "";

  return `
    <a class="back" href="#/">← Kampaně</a>
    <div class="page-head">
      <div>
        <h1>${escapeHtml(campaign.name)} ${statusBadge(summary.total_recipients, summary.emails_sent)}</h1>
        <p>${escapeHtml(templateLabel(scenarios, campaign.file_path))}${category}</p>
      </div>
      <div class="head-actions">
        <a class="btn btn-secondary" href="${escapeHtml(debriefUrl(campaign.file_path))}" target="_blank" rel="noopener">Stránka po kliknutí ↗</a>
        ${sendButton}
        <button class="btn btn-danger" id="delete-btn">Smazat</button>
      </div>
    </div>
    <div id="notice">${notice}</div>

    <div class="stats">
      ${statCard("Příjemci", summary.total_recipients)}
      ${statCard("Odeslané e-maily", summary.emails_sent, "", pending ? `${pending} čeká na odeslání` : "všem odesláno")}
      ${statCard("Kliknulo na odkaz", summary.total_clicks, danger, `z ${plural(summary.emails_sent, "odeslaného", "odeslaných", "odeslaných")}`)}
      <div class="card stat">
        <div class="stat-label">Míra prokliku</div>
        <div class="stat-value ${danger}">${rate}</div>
        ${meter(summary.click_through_rate)}
      </div>
    </div>

    <div class="card card-pad section-gap">
      <dl class="meta-grid">
        <div><dt>Šablona</dt><dd>${escapeHtml(fileName(campaign.file_path))}</dd></div>
        <div><dt>Předmět e-mailu</dt><dd>${escapeHtml(subject)}</dd></div>
        <div><dt>Vytvořeno</dt><dd>${formatDate(campaign.created_at)}</dd></div>
      </dl>
    </div>

    <div class="two-col">
      ${tableCard(
        "Kdo kliknul",
        "Zaměstnanci, kteří otevřeli odkaz v e-mailu.",
        ["Příjemce", "Kliknutí"],
        clickedRows(clicked, summary.emails_sent),
      )}
      ${tableCard(
        "Komu bylo odesláno",
        `${plural(summary.total_recipients, "příjemce", "příjemci", "příjemců")} v kampani.`,
        ["Příjemce", "Odesláno", "Výsledek"],
        recipients.map(recipientRow).join(""),
      )}
    </div>`;
}

function statCard(label, value, valueClass = "", sub = "") {
  return `
    <div class="card stat">
      <div class="stat-label">${label}</div>
      <div class="stat-value ${valueClass}">${value}</div>
      ${sub ? `<div class="stat-sub">${sub}</div>` : ""}
    </div>`;
}

function tableCard(title, description, columns, rows) {
  return `
    <div class="card">
      <div class="card-head">
        <div><h2>${title}</h2><p>${description}</p></div>
      </div>
      <div class="table-wrap">
        <table>
          <thead><tr>${columns.map((column) => `<th>${column}</th>`).join("")}</tr></thead>
          <tbody>${rows}</tbody>
        </table>
      </div>
    </div>`;
}

function personCell(recipient) {
  return `<td>${escapeHtml(recipient.name)}<span class="cell-sub">${escapeHtml(recipient.email)}</span></td>`;
}

function clickedRows(clicked, emailsSent) {
  if (clicked.length === 0) {
    const message = emailsSent ? "Zatím nikdo neklikl." : "E-maily ještě nebyly odeslány.";
    return `<tr><td colspan="2" class="empty-row">${message}</td></tr>`;
  }
  return clicked
    .map((recipient) => `<tr>${personCell(recipient)}<td>${formatDate(recipient.clicked_at)}</td></tr>`)
    .join("");
}

function recipientRow(recipient) {
  const sentAt = recipient.sent ? formatDate(recipient.sent_at) : badge("pending", "Čeká na odeslání");
  let result = "";
  if (recipient.sent && recipient.clicked) result = badge("clicked", "Kliknul/a");
  else if (recipient.sent) result = badge("safe", "Neklikl/a");

  return `<tr>${personCell(recipient)}<td>${sentAt}</td><td>${result}</td></tr>`;
}
