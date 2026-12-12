import { api, getScenarios, renderScenario, SENDER_NAME } from "../api.js";
import { escapeHtml, plural, stripNote } from "../format.js";
import { parseRecipients } from "../recipients.js";
import { alertBox, setPage, view } from "../ui.js";

const RECIPIENTS_HINT = "Jeden příjemce na řádek. Jméno je nepovinné.";

const PREVIEW_SAMPLE = {
  recipient_name: "Jan Novák",
  recipient_email: "jan.novak@firma.example",
  tracking_url: "#",
};

export async function renderNew() {
  setPage("Nová kampaň", "new");
  const scenarios = await getScenarios();
  const sendable = [...scenarios.values()].filter((scenario) => !scenario.is_reference);

  view.innerHTML = pageHtml(sendable);

  const form = view.querySelector("#campaign-form");
  const scenarioSelect = form.querySelector("#scenario");
  const recipientsInput = form.querySelector("#recipients");
  const submitButton = form.querySelector("button[type=submit]");
  const errorBox = view.querySelector("#form-error");

  const showErrors = (messages) => {
    errorBox.innerHTML = alertBox("error", messages.join("\n")).replaceAll("\n", "<br>");
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  scenarioSelect.addEventListener("change", () => updatePreview(scenarioSelect.value));
  recipientsInput.addEventListener("input", () => updateRecipientCount(recipientsInput.value));
  fitPreview(view.querySelector("#preview-viewport"), view.querySelector("#preview"));
  updatePreview(scenarioSelect.value);

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    errorBox.innerHTML = "";

    const name = form.name.value.trim();
    const { recipients, invalidLines } = parseRecipients(recipientsInput.value);
    const problems = validate(name, recipients, invalidLines);
    if (problems.length) {
      showErrors(problems);
      return;
    }

    submitButton.disabled = true;
    submitButton.textContent = "Vytvářím…";
    try {
      const campaign = await api("/api/v1/campaigns", {
        method: "POST",
        body: { name, file_path: scenarioSelect.value, recipients },
      });
      location.hash = `#/campaign/${campaign.id}`;
    } catch (error) {
      showErrors([error.message]);
      submitButton.disabled = false;
      submitButton.textContent = "Vytvořit kampaň";
    }
  });
}

function validate(name, recipients, invalidLines) {
  const problems = [];
  if (!name) problems.push("Vyplňte název kampaně.");
  if (invalidLines.length) {
    const where = invalidLines.length === 1 ? "Na řádku" : "Na řádcích";
    problems.push(`${where} ${invalidLines.join(", ")} chybí platný e-mail.`);
  }
  if (!recipients.length) problems.push("Přidejte alespoň jednoho příjemce.");
  return problems;
}

function updateRecipientCount(text) {
  const { recipients, invalidLines } = parseRecipients(text);
  const hint = view.querySelector("#recipient-count");

  if (invalidLines.length) {
    const valid = plural(recipients.length, "platný příjemce", "platní příjemci", "platných příjemců");
    hint.textContent = `${valid} · neplatné řádky: ${invalidLines.join(", ")}`;
  } else if (recipients.length) {
    hint.textContent = plural(recipients.length, "příjemce", "příjemci", "příjemců");
  } else {
    hint.textContent = RECIPIENTS_HINT;
  }
}

// Scale the fixed-width email preview down so the whole email fits the card.
function fitPreview(viewport, frame) {
  const fit = () => {
    const scale = Math.min(1, viewport.clientWidth / frame.offsetWidth);
    frame.style.transform = `scale(${scale})`;
    frame.style.height = `${viewport.clientHeight / scale}px`;
  };
  new ResizeObserver(fit).observe(viewport);
  fit();
}

let latestPreview = 0;

async function updatePreview(filePath) {
  const requestId = ++latestPreview;
  const meta = view.querySelector("#preview-meta");
  try {
    const email = await renderScenario(filePath, PREVIEW_SAMPLE);
    if (requestId !== latestPreview) return; // a newer template was selected meanwhile
    meta.innerHTML = `
      <div><b>Od:</b> ${escapeHtml(stripNote(email.sender))}</div>
      <div><b>Předmět:</b> ${escapeHtml(email.subject)}</div>`;
    view.querySelector("#preview").srcdoc = email.html_rendered;
  } catch (error) {
    meta.innerHTML = `<span class="muted">${escapeHtml(error.message)}</span>`;
  }
}

function scenarioOption(scenario) {
  const brand = stripNote(scenario.brand_impersonated);
  const subject = scenario.subject.replace(/\{\{\s*sender_display_name\s*\}\}/g, SENDER_NAME);
  return `<option value="${escapeHtml(scenario.file_path)}">${escapeHtml(`${brand} – ${subject}`)}</option>`;
}

function pageHtml(scenarios) {
  return `
    <a class="back" href="#/">← Kampaně</a>
    <div class="page-head">
      <div>
        <h1>Nová kampaň</h1>
        <p>Vyberte šablonu a komu se má simulační e-mail rozeslat. E-maily odešlete až z detailu kampaně.</p>
      </div>
    </div>
    <div id="form-error"></div>
    <form id="campaign-form" class="form-grid" novalidate>
      <div class="card card-pad">
        <div class="field">
          <label for="name">Název kampaně</label>
          <input id="name" name="name" required maxlength="200" placeholder="např. Q4 – kontrola účetního oddělení">
        </div>
        <div class="field">
          <label for="scenario">Šablona e-mailu</label>
          <select id="scenario" name="scenario" required>${scenarios.map(scenarioOption).join("")}</select>
        </div>
        <div class="field">
          <label for="recipients">Příjemci</label>
          <textarea id="recipients" name="recipients" required placeholder="Jan Novák &lt;jan.novak@firma.cz&gt;&#10;petra.svobodova@firma.cz&#10;Karel Dvořák, karel.dvorak@firma.cz"></textarea>
          <span class="hint" id="recipient-count">${RECIPIENTS_HINT}</span>
        </div>
        <div class="form-actions">
          <a class="btn btn-secondary" href="#/">Zrušit</a>
          <button class="btn btn-primary" type="submit">Vytvořit kampaň</button>
        </div>
      </div>

      <div class="card">
        <div class="card-head">
          <div>
            <h2>Náhled e-mailu</h2>
            <p>Takto e-mail uvidí příjemce (ukázková data).</p>
          </div>
        </div>
        <div class="preview-meta" id="preview-meta"></div>
        <div class="preview-viewport" id="preview-viewport">
          <iframe class="preview-frame" id="preview" title="Náhled e-mailu" sandbox></iframe>
        </div>
      </div>
    </form>`;
}
