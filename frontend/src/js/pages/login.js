import { api } from "../api.js";
import { alertBox, setPage, view } from "../ui.js";

export function renderLogin(onLogin) {
  setPage("Přihlášení");
  view.innerHTML = `
    <div class="login-page">
    <div class="login-head">
      <h1>Přihlášení do administrace</h1>
      <p>Přihlaste se pro správu kampaní a zobrazení výsledků.</p>
    </div>
    <div id="login-error" role="alert"></div>
    <form class="card card-pad login-form" id="login-form">
      <div class="field">
        <label for="email">E-mail</label>
        <input id="email" name="email" type="email" autocomplete="username" required maxlength="254">
      </div>
      <div class="field">
        <label for="password">Heslo</label>
        <input id="password" name="password" type="password" autocomplete="current-password" required maxlength="1024">
      </div>
      <button class="btn btn-primary" type="submit">Přihlásit se</button>
    </form>
    </div>`;

  const form = view.querySelector("#login-form");
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const button = form.querySelector("button");
    const errors = view.querySelector("#login-error");
    errors.innerHTML = "";
    button.disabled = true;
    button.textContent = "Přihlašuji…";
    try {
      await api("/api/auth/login", {
        method: "POST",
        body: { email: form.email.value.trim(), password: form.password.value },
      });
      form.password.value = "";
      await onLogin();
    } catch (error) {
      errors.innerHTML = alertBox("error", error.message);
      button.disabled = false;
      button.textContent = "Přihlásit se";
    }
  });
}
