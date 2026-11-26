const status = document.querySelector("#api-status");

try {
  const response = await fetch("/api/health");
  if (!response.ok) {
    throw new Error(`Health check returned HTTP ${response.status}`);
  }

  const result = await response.json();
  status.textContent = result.status === "ok"
    ? "Backend connected."
    : "Unexpected backend status.";
} catch {
  status.textContent = "Could not connect to the backend.";
}

try {
  const response = await fetch("/api/demo-exercise");
  if (!response.ok) {
    throw new Error(`Demo exercise returned HTTP ${response.status}`);
  }

  const { url } = await response.json();
  const link = document.querySelector("#demo-link");
  link.href = url;
  link.textContent = url;
  document.querySelector("#demo-exercise").hidden = false;
} catch {
  document.querySelector("#demo-error").hidden = false;
}
