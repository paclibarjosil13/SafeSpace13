/* Staff dashboard (live counts, recent cases, 30-day trend) and Analytics (date-range summary, CSV export). */
"use strict";
(function () {
  if (document.body.dataset.page !== "staff") return;
  const { api, el, clear, toast, fieldErrors } = SS;
  const L = SS.LABELS;

  function bars(map, labels) {
    const max = Math.max(1, ...Object.values(map));
    const ul = el("ul", { class: "bars" });
    for (const [k, v] of Object.entries(map)) {
      const fill = el("span", { class: "fill" }); fill.style.width = (v / max) * 100 + "%";
      ul.append(el("li", {}, el("span", { text: labels[k] || k }), el("span", { class: "track" }, fill), el("span", { class: "v", text: v })));
    }
    return ul;
  }

  SS.views.dashboard = async function () {
    const cards = clear(document.getElementById("stat-cards"));
    try {
      const { data } = await api("GET", "/api/dashboard/stats");
      const stat = (n, l) => el("div", { class: "stat" }, el("div", { class: "n", text: n }), el("div", { class: "l", text: l }));
      cards.append(stat(data.total, "Total reports"), ...Object.entries(data.by_status).map(([s, n]) => stat(n, L.statuses[s])),
        stat(data.high_urgency_open, "High urgency & open"), stat(data.follow_ups_due, "Follow-ups due"));

      const recent = clear(document.getElementById("recent"));
      if (!data.recent.length) recent.append(el("div", { class: "empty", text: "No reports yet." }));
      else {
        const t = el("table", { class: "table" }, el("thead", {}, el("tr", {}, ...["Reference", "Category", "Status"].map((h) => el("th", { scope: "col", text: h })))));
        const tb = el("tbody");
        data.recent.forEach((r) => tb.append(el("tr", {}, el("td", { class: "mono" }, el("a", { href: "#/reports", onclick: () => setTimeout(() => SS.openReport && SS.openReport(r.report_id), 50), text: r.reference_code })),
          el("td", { text: L.categories[r.incident_category] }), el("td", {}, SS.statusBadge(r.status)))));
        t.append(tb); recent.append(t);
      }

      const trend = clear(document.getElementById("trend")), max = Math.max(1, ...data.trend_30_days.map((d) => d.count));
      data.trend_30_days.forEach((d) => {
        const b = el("div", { class: "bar" + (d.count ? "" : " zero"), title: `${d.date}: ${d.count}` }); b.style.height = Math.max(2, (d.count / max) * 100) + "%"; trend.append(b);
      });
      document.getElementById("trend-note").textContent = `Peak: ${max === 1 && !data.trend_30_days.some((d) => d.count) ? 0 : max} in a day · ${data.trend_30_days.reduce((a, d) => a + d.count, 0)} reports in 30 days`;
    } catch (e) { toast(e.message, "error"); }
  };

  /* ---- analytics ---- */
  const form = document.getElementById("range-form");
  const qs = () => {
    const p = new URLSearchParams();
    for (const n of ["date_from", "date_to", "status"]) if (form.elements[n].value) p.set(n, form.elements[n].value);
    return p.toString();
  };

  async function loadSummary() {
    const err = document.getElementById("range-error"); err.textContent = "";
    const out = clear(document.getElementById("summary"));
    try {
      const { data } = await api("GET", "/api/reports/summary?" + qs());
      out.append(
        el("div", { class: "card" }, el("h2", { text: `Reports in range: ${data.total}` }), el("p", { class: "muted", text: `${data.anonymous_count} submitted anonymously` }), el("h3", { text: "By status" }), bars(data.by_status, L.statuses)),
        el("div", { class: "card" }, el("h3", { text: "By category" }), bars(data.by_category, L.categories), el("h3", { text: "By urgency" }), bars(data.by_urgency, L.urgency_levels)));
    } catch (e) { err.textContent = e.message; }
  }

  form.addEventListener("submit", (ev) => { ev.preventDefault(); loadSummary(); });
  document.getElementById("export-btn").addEventListener("click", async () => {
    try {
      const res = await fetch("/api/reports/export?" + qs(), { credentials: "same-origin" });
      if (!res.ok) throw new SS.ApiError(res.status, (await res.json()).message);
      const url = URL.createObjectURL(await res.blob());
      const a = el("a", { href: url, download: "safespace_summary.csv" }); document.body.append(a); a.click(); a.remove(); URL.revokeObjectURL(url);
      toast("Export downloaded.", "success");
    } catch (e) { toast(e.message, "error"); }
  });
  SS.views.analytics = loadSummary;
})();
