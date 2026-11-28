/* Staff sign-in page, staff session bootstrap + hash router, and Settings view. */
"use strict";
(function () {
  const { api, el, clear, toast, fieldErrors } = SS;
  const page = document.body.dataset.page;

  /* ---- login page ---- */
  if (page === "login") {
    const form = document.getElementById("login-form");
    form.addEventListener("submit", async (ev) => {
      ev.preventDefault();
      const btn = document.getElementById("login-btn"), err = document.getElementById("form-error");
      err.textContent = ""; fieldErrors(form, {});
      const errors = {};
      if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(form.elements.email.value.trim())) errors.email = "Enter a valid email address.";
      if (!form.elements.password.value) errors.password = "Password is required.";
      if (Object.keys(errors).length) return fieldErrors(form, errors);
      btn.disabled = true; btn.textContent = "Signing in…";
      try {
        await api("POST", "/api/auth/login", { email: form.elements.email.value.trim(), password: form.elements.password.value });
        window.location.href = "/staff";
      } catch (e) { err.textContent = e.message; fieldErrors(form, e.errors); form.elements.password.value = ""; }
      finally { btn.disabled = false; btn.textContent = "Sign in"; }
    });
    return;
  }
  if (page !== "staff") return;

  /* ---- staff shell ---- */
  SS.user = null;
  const VIEWS = ["dashboard", "reports", "analytics", "settings"];

  function show() {
    const name = (location.hash.match(/^#\/(\w+)/) || [])[1];
    const view = VIEWS.includes(name) ? name : "dashboard";
    VIEWS.forEach((v) => (document.getElementById("view-" + v).hidden = v !== view));
    document.querySelectorAll("#staff-nav a").forEach((a) => (a.dataset.view === view ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current")));
    if (SS.views[view]) SS.views[view]();
    document.getElementById("h-" + { dashboard: "dash", reports: "reports", analytics: "an", settings: "set" }[view]).focus?.();
  }

  async function boot() {
    try {
      const { data } = await api("GET", "/api/auth/me");
      SS.user = data;
    } catch (e) {
      if (e.status === 403) { document.getElementById("boot").textContent = e.message + " Please sign out and contact an administrator."; return; }
      document.getElementById("boot").textContent = "Could not verify your session. " + e.message; return;
    }
    SS.fillSelects();
    document.getElementById("boot").hidden = true;
    document.getElementById("staff-nav").hidden = false;
    document.getElementById("who").textContent = `${SS.user.display_name} · ${SS.LABELS.roles[SS.user.role]}`;
    window.addEventListener("hashchange", show);
    show();
  }

  document.getElementById("logout-btn").addEventListener("click", async () => {
    try { await api("POST", "/api/auth/logout"); } catch (e) { /* cookie cleared server-side when reachable */ }
    window.location.href = "/staff/login";
  });

  /* ---- Settings view ---- */
  const profile = document.getElementById("profile-form");
  profile.addEventListener("submit", async (ev) => {
    ev.preventDefault(); fieldErrors(profile, {});
    const name = profile.elements.display_name.value.trim();
    if (name.length < 2) return fieldErrors(profile, { display_name: "Display name must be at least 2 characters." });
    try {
      const { data } = await api("PUT", "/api/auth/me", { display_name: name });
      SS.user = data; document.getElementById("who").textContent = `${data.display_name} · ${SS.LABELS.roles[data.role]}`;
      toast("Profile updated.", "success");
    } catch (e) { fieldErrors(profile, e.errors); toast(e.message, "error"); }
  });

  async function loadUsers() {
    const body = clear(document.getElementById("users-body"));
    try {
      const { data } = await api("GET", "/api/users");
      for (const u of data.items) {
        const self = u.user_id === SS.user.user_id;
        const toggle = el("button", { class: "btn btn-small btn-secondary", type: "button", disabled: self, text: u.active ? "Deactivate" : "Activate",
          onclick: async () => { try { await api("PUT", `/api/users/${u.user_id}`, { active: !u.active }); toast("Account updated.", "success"); loadUsers(); } catch (e) { toast(e.message, "error"); } } });
        body.append(el("tr", {}, el("td", { text: u.display_name }), el("td", { text: u.email }), el("td", { text: SS.LABELS.roles[u.role] || u.role }),
          el("td", { text: u.active ? "Yes" : "No" }), el("td", {}, toggle)));
      }
    } catch (e) { toast(e.message, "error"); }
  }

  const userForm = document.getElementById("user-form");
  userForm.addEventListener("submit", async (ev) => {
    ev.preventDefault(); fieldErrors(userForm, {}, "u-");
    const d = Object.fromEntries(new FormData(userForm));
    const errors = {};
    if ((d.display_name || "").trim().length < 2) errors.display_name = "Enter a name (2+ characters).";
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(d.email || "")) errors.email = "Enter a valid email.";
    if ((d.password || "").length < 10) errors.password = "Password must be at least 10 characters.";
    if (Object.keys(errors).length) { for (const [f, m] of Object.entries(errors)) document.getElementById("err-u-" + f).textContent = m; return; }
    try {
      await api("POST", "/api/users", d); userForm.reset(); toast("Staff account created.", "success"); loadUsers();
    } catch (e) {
      for (const [f, m] of Object.entries(e.errors || {})) { const t = document.getElementById("err-u-" + f); if (t) t.textContent = m; }
      toast(e.message, "error");
    }
  });

  SS.views.settings = function () {
    profile.elements.display_name.value = SS.user.display_name;
    document.getElementById("p-email").textContent = SS.user.email;
    document.getElementById("p-role").textContent = SS.LABELS.roles[SS.user.role];
    const admin = SS.user.role === "admin";
    document.getElementById("admin-panel").hidden = !admin;
    if (admin) loadUsers();
  };

  boot();
})();
