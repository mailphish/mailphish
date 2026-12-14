import { api, SENDER_NAME } from "./api.js";
import { stripNote } from "./format.js";

async function loadDebrief() {
  const filePath = new URLSearchParams(location.search).get("file_path");
  if (!filePath) return;

  const status = document.querySelector("#scenario-status");
  status.hidden = false;
  status.textContent = "Načítám vysvětlení tohoto e-mailu…";

  try {
    const scenario = await api(`/api/v1/debrief?${new URLSearchParams({ file_path: filePath })}`);
    document.querySelector("#scenario-brand").textContent = stripNote(scenario.brand_impersonated);
    document.querySelector("#scenario-subject").textContent = scenario.subject.replace(
      /\{\{\s*sender_display_name\s*\}\}/g, SENDER_NAME,
    );
    document.querySelector("#scenario-flags").replaceChildren(
      ...scenario.red_flags.map((flag) => {
        const item = document.createElement("li");
        item.textContent = flag;
        return item;
      }),
    );
    document.querySelector("#scenario-debrief").hidden = false;
    status.hidden = true;
  } catch {
    status.textContent = "Vysvětlení konkrétního e-mailu se nepodařilo načíst. Níže najdete obecné rady, jak phishing rozpoznat.";
  }
}

loadDebrief();
