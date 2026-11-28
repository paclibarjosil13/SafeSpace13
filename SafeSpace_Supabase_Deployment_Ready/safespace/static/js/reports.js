/* Staff report management: searchable list, detail dialog, edit (pre-filled), delete with confirmation,
   and staff-only follow-up actions (interventions). Every operation calls the Flask API. */
"use strict";
(function () {
  if (document.body.dataset.page !== "staff") return;
  const { api, el, clear, toast, fieldErrors } = SS;
  const L = SS.LABELS;
  const state = { page: 1, size: 10, staff: [] };

  /* ---------- list / search / filter ---------- */
  const filterForm = document.getElementById("filter-form");
  const params = () => {
    const p = new URLSearchParams({ page: state.page, page_size: state.size });
    for (const [k, v] of new FormData(filterForm)) if (v) p.set(k, v);
    return p.toString();
  };

  async function loadReports() {
    const body = clear(document.getElementById("reports-body")), empty = document.getElementById("reports-empty");
    document.getElementById("filter-error").textContent = "";
    try {
      const { data } = await api("GET", "/api/reports?" + params());
      empty.hidden = data.items.length > 0;
      document.getElementById("reports-table").hidden = data.items.length === 0;
      const names = Object.fromEntries(state.staff.map((s) => [s.user_id, s.display_name]));
      for (const r of data.items) {
        body.append(el("tr", {},
          el("td", { class: "mono", text: r.reference_code }), el("td", { text: SS.fmtDate(r.created_at) }), el("td", { text: SS.fmtDate(r.incident_date) }),
          el("td", { text: L.categories[r.incident_category] || r.incident_category }), el("td", {}, SS.urgencyBadge(r.urgency_level)), el("td", {}, SS.statusBadge(r.status)),
          el("td", { text: r.assigned_staff_id ? names[r.assigned_staff_id] || "Assigned" : "—" }),
          el("td", {}, el("button", { class: "btn btn-small btn-primary", type: "button", onclick: () => openReport(r.report_id), "aria-label": "View report " + r.reference_code, text: "View" }))));
      }
      renderPager(data);
    } catch (e) {
      if (e.errors && Object.keys(e.errors).length) document.getElementById("filter-error").textContent = Object.values(e.errors).join(" ");
      else toast(e.message, "error");
    }
  }

  function renderPager(d) {
    const p = clear(document.getElementById("pager"));
    if (d.total === 0) return;
    p.append(el("button", { class: "btn btn-small btn-secondary", type: "button", disabled: d.page <= 1, text: "← Previous", onclick: () => { state.page--; loadReports(); } }),
      el("span", { text: `Page ${d.page} of ${d.total_pages} · ${d.total} report${d.total === 1 ? "" : "s"}` }),
      el("button", { class: "btn btn-small btn-secondary", type: "button", disabled: d.page >= d.total_pages, text: "Next →", onclick: () => { state.page++; loadReports(); } }));
  }

  filterForm.addEventListener("submit", (ev) => { ev.preventDefault(); state.page = 1; loadReports(); });
  filterForm.addEventListener("reset", () => setTimeout(() => { state.page = 1; loadReports(); }, 0));

  async function loadStaff() {
    try { state.staff = (await api("GET", "/api/staff-directory")).data.items; } catch (e) { state.staff = []; }
  }
  SS.views.reports = async function () { await loadStaff(); loadReports(); };

  /* ---------- detail dialog ---------- */
  const dlg = document.getElementById("report-dialog"), dbody = document.getElementById("rd-body");
  document.getElementById("rd-close").addEventListener("click", () => dlg.close());
  let current = null;

  async function openReport(id) {
    try {
      if (!state.staff.length) await loadStaff();
      const { data } = await api("GET", "/api/reports/" + id);
      current = data;
      renderDetail();
      if (!dlg.open) dlg.showModal();
    } catch (e) { toast(e.message, "error"); }
  }
  SS.openReport = openReport;

  const staffName = (id) => (state.staff.find((s) => s.user_id === id) || {}).display_name || (id ? "Assigned staff" : "Unassigned");
  const row = (dt, dd) => [el("dt", { text: dt }), el("dd", {}, dd === null || dd === undefined || dd === "" ? "—" : dd)];

  function renderDetail() {
    const r = current;
    document.getElementById("rd-title").textContent = "Report " + r.reference_code;
    clear(dbody);
    const actions = el("div", { class: "actions" },
      el("button", { class: "btn btn-primary", type: "button", text: "Edit report", onclick: renderEdit }),
      SS.user.role === "admin" ? el("button", { class: "btn btn-danger", type: "button", text: "Delete report", onclick: removeReport }) : null);
    dbody.append(el("div", { class: "detail" },
      el("p", {}, SS.statusBadge(r.status), " ", SS.urgencyBadge(r.urgency_level)),
      el("dl", {},
        ...row("Received", SS.fmtDate(r.created_at)), ...row("Last updated", SS.fmtDate(r.updated_at)),
        ...row("Incident date", SS.fmtDate(r.incident_date)), ...row("Category", L.categories[r.incident_category]),
        ...row("Location", r.incident_location), ...row("Assigned to", staffName(r.assigned_staff_id)),
        ...row("Reporter type", L.reporter_types[r.reporter_type]),
        ...row("Reporter", r.is_anonymous ? "Anonymous" : r.reporter_name), ...row("Contact", r.reporter_contact),
        ...row("Description", r.description), ...row("People involved", r.people_involved),
        ...row("Witnesses", r.witness_details), ...row("Evidence (description)", r.evidence_file_metadata)),
      actions), el("hr"), el("div", { id: "iv-section" }));
    loadInterventions();
  }

  /* ---------- edit (pre-filled) ---------- */
  function select(name, map, value, anyLabel) {
    const s = el("select", { id: "e-" + name, name });
    if (anyLabel) s.append(el("option", { value: "", text: anyLabel }));
    for (const [v, l] of Object.entries(map)) s.append(el("option", { value: v, text: l }));
    s.value = value || ""; return s;
  }
  const fld = (name, label, input) => el("div", { class: "field" }, el("label", { for: "e-" + name, text: label }), input, el("p", { class: "error", id: "err-" + name, role: "alert" }));

  function renderEdit() {
    const r = current;
    const staffMap = Object.fromEntries(state.staff.map((s) => [s.user_id, s.display_name]));
    const form = el("form", { class: "form", novalidate: true },
      el("p", { class: "muted small", text: "The reporter's original description cannot be edited, to preserve the record." }),
      fld("status", "Status", select("status", L.statuses, r.status)),
      fld("urgency_level", "Urgency", select("urgency_level", L.urgency_levels, r.urgency_level)),
      fld("incident_category", "Category", select("incident_category", L.categories, r.incident_category)),
      fld("incident_date", "Incident date", el("input", { id: "e-incident_date", name: "incident_date", type: "date", value: r.incident_date, max: SS.todayISO() })),
      fld("incident_location", "Location", el("input", { id: "e-incident_location", name: "incident_location", type: "text", maxlength: 100, value: r.incident_location || "" })),
      fld("assigned_staff_id", "Assigned to", select("assigned_staff_id", staffMap, r.assigned_staff_id, "Unassigned")),
      fld("people_involved", "People involved", el("textarea", { id: "e-people_involved", name: "people_involved", rows: 2, maxlength: 500, text: r.people_involved || "" })),
      fld("witness_details", "Witnesses", el("textarea", { id: "e-witness_details", name: "witness_details", rows: 2, maxlength: 500, text: r.witness_details || "" })),
      el("p", { class: "error", id: "edit-error", role: "alert" }),
      el("div", { class: "actions" }, el("button", { class: "btn btn-primary", type: "submit", text: "Save changes" }),
        el("button", { class: "btn btn-secondary", type: "button", text: "Cancel", onclick: renderDetail })));
    form.addEventListener("submit", async (ev) => {
      ev.preventDefault();
      const f = form.elements, body = {
        status: f.status.value, urgency_level: f.urgency_level.value, incident_category: f.incident_category.value,
        incident_date: f.incident_date.value, incident_location: f.incident_location.value.trim(),
        assigned_staff_id: f.assigned_staff_id.value || null, people_involved: f.people_involved.value.trim(), witness_details: f.witness_details.value.trim(),
      };
      fieldErrors(form, {});
      if (!body.incident_date) return fieldErrors(form, { incident_date: "Incident date is required." });
      try {
        const res = await api("PUT", "/api/reports/" + r.report_id, body);
        current = res.data; toast("Report updated.", "success"); renderDetail(); loadReports();
      } catch (e) { fieldErrors(form, e.errors); document.getElementById("edit-error").textContent = e.message; toast(e.message, "error"); }
    });
    clear(dbody).append(form);
    form.elements.status.focus();
  }

  /* ---------- delete with confirmation ---------- */
  const cdlg = document.getElementById("confirm-dialog");
  function confirmDialog(message, yesLabel) {
    return new Promise((resolve) => {
      document.getElementById("cd-msg").textContent = message;
      document.getElementById("cd-yes").textContent = yesLabel || "Yes, delete";
      const done = (v) => { cdlg.close(); resolve(v); };
      document.getElementById("cd-yes").onclick = () => done(true);
      document.getElementById("cd-no").onclick = () => done(false);
      cdlg.oncancel = () => resolve(false);
      cdlg.showModal();
    });
  }

  async function removeReport() {
    const ok = await confirmDialog(`Permanently delete report ${current.reference_code} and all of its follow-up actions? This cannot be undone. Consider setting the status to “Closed” instead.`);
    if (!ok) return;
    try { await api("DELETE", "/api/reports/" + current.report_id); toast("Report deleted.", "success"); dlg.close(); loadReports(); }
    catch (e) { toast(e.message, "error"); }
  }

  /* ---------- interventions (staff-only) ---------- */
  async function loadInterventions() {
    const box = clear(document.getElementById("iv-section"));
    box.append(el("h3", {}, "Follow-up actions ", el("span", { class: "staff-only", text: "Staff only" })));
    try {
      const { data } = await api("GET", "/api/interventions?report_id=" + encodeURIComponent(current.report_id));
      if (!data.items.length) box.append(el("p", { class: "muted", text: "No follow-up actions recorded yet." }));
      data.items.forEach((i) => box.append(ivCard(i)));
    } catch (e) { box.append(el("p", { class: "error", text: e.message })); }
    box.append(ivForm(null));
  }

  function ivCard(i) {
    const own = SS.user.role === "admin" || i.handled_by_user_id === SS.user.user_id;
    return el("div", { class: "iv" },
      el("strong", { text: L.action_types[i.action_type] || i.action_type }), el("span", { class: "muted", text: ` · ${SS.fmtDate(i.action_date)} · ${i.handled_by_name || "Staff"}` }),
      el("p", { text: i.action_notes }),
      i.next_follow_up_date ? el("p", { class: "muted small", text: "Next follow-up: " + SS.fmtDate(i.next_follow_up_date) }) : null,
      own ? el("div", { class: "actions" },
        el("button", { class: "btn btn-small btn-secondary", type: "button", text: "Edit", onclick: (ev) => ev.target.closest(".iv").replaceWith(ivForm(i)) }),
        el("button", { class: "btn btn-small btn-danger", type: "button", text: "Delete", onclick: async () => {
          if (!(await confirmDialog("Delete this follow-up action? This cannot be undone."))) return;
          try { await api("DELETE", "/api/interventions/" + i.intervention_id); toast("Follow-up action deleted.", "success"); loadInterventions(); } catch (e) { toast(e.message, "error"); }
        } })) : null);
  }

  function ivForm(existing) {
    const i = existing || {};
    const form = el("form", { class: "form", novalidate: true },
      el("h4", { text: existing ? "Edit follow-up action" : "Add follow-up action" }),
      fld("action_type", "Action type", select("action_type", L.action_types, i.action_type, "Select…")),
      fld("action_date", "Action date", el("input", { id: "e-action_date", name: "action_date", type: "date", value: i.action_date || SS.todayISO() })),
      fld("action_notes", "Notes (visible to staff only)", el("textarea", { id: "e-action_notes", name: "action_notes", rows: 3, maxlength: 3000, text: i.action_notes || "" })),
      fld("next_follow_up_date", "Next follow-up date (optional)", el("input", { id: "e-next_follow_up_date", name: "next_follow_up_date", type: "date", value: i.next_follow_up_date || "" })),
      el("div", { class: "actions" }, el("button", { class: "btn btn-primary", type: "submit", text: existing ? "Save action" : "Add action" }),
        existing ? el("button", { class: "btn btn-secondary", type: "button", text: "Cancel", onclick: loadInterventions }) : null));
    form.addEventListener("submit", async (ev) => {
      ev.preventDefault(); fieldErrors(form, {});
      const f = form.elements, body = { action_type: f.action_type.value, action_date: f.action_date.value, action_notes: f.action_notes.value.trim(), next_follow_up_date: f.next_follow_up_date.value || null };
      const errors = {};
      if (!body.action_type) errors.action_type = "Choose an action type.";
      if (!body.action_date) errors.action_date = "Action date is required.";
      if (body.action_notes.length < 3) errors.action_notes = "Please enter notes (at least 3 characters).";
      if (body.next_follow_up_date && body.action_date && body.next_follow_up_date < body.action_date) errors.next_follow_up_date = "Follow-up cannot be before the action date.";
      if (Object.keys(errors).length) return fieldErrors(form, errors);
      try {
        if (existing) await api("PUT", "/api/interventions/" + i.intervention_id, body);
        else await api("POST", "/api/interventions", { ...body, report_id: current.report_id });
        toast("Follow-up action saved.", "success"); loadInterventions();
      } catch (e) { fieldErrors(form, e.errors); toast(e.message, "error"); }
    });
    return form;
  }
})();
