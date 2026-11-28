/* SafeSpace shared helpers + public pages (report form, status lookup).
   All data access goes through the Flask API with fetch(); the browser never talks directly to Supabase.
   User-supplied text is only ever inserted with textContent (never innerHTML). */
"use strict";
window.SS = (function () {
  const LABELS = {
    statuses: { new: "New", under_review: "Under review", action_planned: "Action planned", resolved: "Resolved", closed: "Closed" },
    categories: { physical: "Physical", verbal: "Verbal", social_exclusion: "Social exclusion", cyberbullying: "Cyberbullying", harassment: "Harassment", discrimination: "Discrimination-based", property_damage: "Property damage", other: "Other" },
    urgency_levels: { low: "Low", medium: "Medium", high: "High" },
    reporter_types: { student: "Student", parent_guardian: "Parent / guardian", staff: "School staff", other: "Other" },
    action_types: { counseling_session: "Counseling session", parent_contact: "Parent/guardian contact", mediation: "Mediation", monitoring: "Monitoring", check_in: "Check-in", referral: "Referral", policy_review: "Policy review", other: "Other" },
    roles: { admin: "Admin", guidance_staff: "Guidance staff" },
  };

  class ApiError extends Error {
    constructor(status, message, errors) { super(message); this.status = status; this.errors = errors || {}; }
  }

  async function api(method, url, body) {
    const opts = { method, credentials: "same-origin", headers: { "X-Requested-With": "SafeSpace" } };
    if (body !== undefined) { opts.headers["Content-Type"] = "application/json"; opts.body = JSON.stringify(body); }
    let res;
    try { res = await fetch(url, opts); }
    catch (e) { throw new ApiError(0, "Cannot reach the server. Check your connection and try again."); }
    const ct = res.headers.get("content-type") || "";
    const json = ct.includes("application/json") ? await res.json() : null;
    if (!res.ok) {
      if (res.status === 401 && document.body.dataset.page === "staff") { window.location.href = "/staff/login"; }
      throw new ApiError(res.status, (json && json.message) || "Request failed.", json && json.errors);
    }
    return json;
  }

  function el(tag, props, ...kids) {
    const n = document.createElement(tag);
    for (const [k, v] of Object.entries(props || {})) {
      if (v === null || v === undefined || v === false) continue;
      if (k === "class") n.className = v;
      else if (k === "text") n.textContent = v;
      else if (k.startsWith("on")) n.addEventListener(k.slice(2), v);
      else n.setAttribute(k, v === true ? "" : v);
    }
    for (const kid of kids.flat()) { if (kid !== null && kid !== undefined && kid !== false) n.append(kid.nodeType ? kid : document.createTextNode(String(kid))); }
    return n;
  }
  const clear = (n) => { while (n.firstChild) n.removeChild(n.firstChild); return n; };

  function toast(msg, type) {
    const t = el("div", { class: "toast " + (type || ""), text: msg });
    document.getElementById("toasts").append(t);
    setTimeout(() => t.remove(), 5000);
  }

  function fillSelects(root) {
    (root || document).querySelectorAll("select[data-options]").forEach((sel) => {
      if (sel.options.length) return;
      if (sel.dataset.any) sel.append(el("option", { value: "", text: sel.dataset.any }));
      else if (sel.name !== "urgency_level") sel.append(el("option", { value: "", text: "Select…" }));
      for (const [v, l] of Object.entries(LABELS[sel.dataset.options])) sel.append(el("option", { value: v, text: l }));
      if (sel.name === "urgency_level") sel.value = "medium";
    });
  }

  function fieldErrors(form, errors, prefix) {
    form.querySelectorAll("[aria-invalid]").forEach((i) => i.removeAttribute("aria-invalid"));
    form.querySelectorAll(".error[id^='err-']").forEach((e) => (e.textContent = ""));
    let first = null;
    for (const [field, msg] of Object.entries(errors || {})) {
      const eid = "err-" + (prefix || "") + field;
      const err = form.querySelector('[id="' + eid + '"]') || document.getElementById(eid);
      const input = form.elements[field];
      if (err) err.textContent = msg;
      if (input && input.setAttribute) { input.setAttribute("aria-invalid", "true"); first = first || input; }
    }
    if (first) first.focus();
  }

  const badge = (cls, text) => el("span", { class: "badge " + cls, text });
  const statusBadge = (s) => badge("b-" + s, LABELS.statuses[s] || s);
  const urgencyBadge = (u) => badge("u-" + u, LABELS.urgency_levels[u] || u);
  const fmtDate = (iso) => (iso ? new Date(iso.length === 10 ? iso + "T00:00:00" : iso).toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" }) : "—");
  const uuid = () => (crypto.randomUUID ? crypto.randomUUID().replace(/-/g, "") : Array.from(crypto.getRandomValues(new Uint8Array(16)), (b) => b.toString(16).padStart(2, "0")).join(""));
  const todayISO = () => { const d = new Date(); d.setMinutes(d.getMinutes() - d.getTimezoneOffset()); return d.toISOString().slice(0, 10); };

  return { LABELS, ApiError, api, el, clear, toast, fillSelects, fieldErrors, statusBadge, urgencyBadge, badge, fmtDate, uuid, todayISO, views: {} };
})();

/* ---------------- Public: submit a report ---------------- */
(function reportPage() {
  const form = document.getElementById("report-form");
  if (!form) return;
  const { api, toast, fieldErrors, todayISO } = SS;
  SS.fillSelects();
  let submissionKey = SS.uuid(); // one-time key: prevents accidental duplicate submissions
  const anon = form.elements.is_anonymous, nameField = document.getElementById("name-field");
  const dateInput = form.elements.incident_date;
  dateInput.max = todayISO();

  anon.addEventListener("change", () => {
    nameField.hidden = anon.checked;
    form.elements.reporter_name.disabled = anon.checked;
    if (anon.checked) form.elements.reporter_name.value = "";
  });
  const desc = form.elements.description, count = document.getElementById("desc-count");
  desc.addEventListener("input", () => (count.textContent = desc.value.length));

  function validate(d) {
    const e = {};
    if (!d.reporter_type) e.reporter_type = "Please choose who is reporting.";
    if (!d.is_anonymous && !d.reporter_name) e.reporter_name = "Enter your name, or choose anonymous.";
    if (!d.incident_date) e.incident_date = "Please choose the date.";
    else if (d.incident_date > todayISO()) e.incident_date = "The date cannot be in the future.";
    if (!d.incident_category) e.incident_category = "Please choose a type of concern.";
    if (!d.description || d.description.length < 10) e.description = "Please describe what happened (at least 10 characters).";
    if (d.reporter_contact && !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(d.reporter_contact) && !/^[0-9+()\-\s]{7,20}$/.test(d.reporter_contact)) e.reporter_contact = "Enter a valid email or phone number, or leave it blank.";
    if (/(https?:\/\/|www\.)/i.test(d.evidence_file_metadata || "")) e.evidence_file_metadata = "Please describe the evidence instead of pasting links.";
    return e;
  }

  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const btn = document.getElementById("submit-btn"), formErr = document.getElementById("form-error");
    formErr.textContent = "";
    const v = (n) => form.elements[n].value.trim();
    const data = {
      reporter_type: v("reporter_type"), is_anonymous: anon.checked, reporter_name: anon.checked ? "" : v("reporter_name"),
      reporter_contact: v("reporter_contact"), incident_date: v("incident_date"), incident_category: v("incident_category"),
      incident_location: v("incident_location"), description: v("description"), people_involved: v("people_involved"),
      witness_details: v("witness_details"), evidence_file_metadata: v("evidence_file_metadata"),
      urgency_level: v("urgency_level"), website: v("website"), submission_key: submissionKey,
    };
    const errors = validate(data);
    fieldErrors(form, errors);
    if (Object.keys(errors).length) { formErr.textContent = "Please fix the highlighted fields and try again."; return; }
    btn.disabled = true; btn.textContent = "Submitting…";
    try {
      const res = await api("POST", "/api/reports", data);
      form.reset(); anon.dispatchEvent(new Event("change")); count.textContent = "0";
      SS.fillSelects(); form.elements.urgency_level.value = "medium";
      submissionKey = SS.uuid();
      document.getElementById("form-panel").hidden = true;
      document.getElementById("ref-code").textContent = res.data.reference_code; // kept in memory only, never in the URL
      const panel = document.getElementById("confirm-panel"); panel.hidden = false; panel.focus();
      toast("Report submitted.", "success");
    } catch (e) {
      fieldErrors(form, e.errors);
      formErr.textContent = e.message;
      toast(e.message, "error");
    } finally { btn.disabled = false; btn.textContent = "Submit report"; }
  });

  document.getElementById("copy-code").addEventListener("click", async () => {
    try { await navigator.clipboard.writeText(document.getElementById("ref-code").textContent); toast("Code copied.", "success"); }
    catch (e) { toast("Copy failed — please select the code and copy it manually.", "error"); }
  });
  document.getElementById("print-code").addEventListener("click", () => window.print());
})();

/* ---------------- Public: status lookup ---------------- */
(function statusPage() {
  const form = document.getElementById("status-form");
  if (!form) return;
  const { api, el, clear, fieldErrors } = SS;
  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const out = document.getElementById("status-result"), btn = document.getElementById("status-btn");
    const code = form.elements.reference_code.value.trim();
    fieldErrors(form, {}); out.hidden = true;
    if (!code) { fieldErrors(form, { reference_code: "Please enter your reference code." }); return; }
    btn.disabled = true;
    try {
      const { data } = await api("POST", "/api/report-status", { reference_code: code });
      clear(out).append(
        el("h2", {}, "Status: ", SS.statusBadge(data.status)), el("p", { text: data.message }),
        el("p", { class: "muted small", text: `Submitted ${SS.fmtDate(data.submitted_on)} · Last updated ${SS.fmtDate(data.last_updated_on)}` }),
        el("p", { class: "muted small", text: "For privacy, report details and staff notes are never shown here." }));
      out.hidden = false; out.focus();
    } catch (e) { fieldErrors(form, { reference_code: e.message }); }
    finally { btn.disabled = false; }
  });
})();
