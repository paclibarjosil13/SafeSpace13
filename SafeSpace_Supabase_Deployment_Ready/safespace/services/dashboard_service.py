"""Real aggregate statistics computed from Supabase PostgreSQL data."""
import csv
import io
from collections import Counter
from datetime import datetime, timedelta, timezone

from utils.privacy import staff_report_list_view
from utils.validators import CATEGORIES, STATUSES, URGENCY_LEVELS

OPEN_STATUSES = ("new", "under_review", "action_planned")


def _tz(name):
    try:
        from zoneinfo import ZoneInfo
        return ZoneInfo(name)
    except Exception:
        return timezone.utc


class DashboardService:
    def __init__(self, reports, interventions, tz_name="Asia/Manila"):
        self.reports, self.interventions, self.tz = reports, interventions, _tz(tz_name)

    def _local_date(self, ts):
        if isinstance(ts, datetime):
            return ts.astimezone(self.tz).date()
        return None

    def stats(self):
        rows = self.reports.all_reports()
        counts = Counter(r.get("status") for r in rows)
        today = datetime.now(self.tz).date()
        days = [today - timedelta(days=i) for i in range(29, -1, -1)]
        per_day = Counter(self._local_date(r.get("created_at")) for r in rows)
        ivs, _ = self.interventions.list()
        due = [i for i in ivs if i.get("next_follow_up_date") and i["next_follow_up_date"] <= today.isoformat()]
        return {
            "total": len(rows),
            "by_status": {s: counts.get(s, 0) for s in STATUSES},
            "high_urgency_open": sum(1 for r in rows if r.get("urgency_level") == "high" and r.get("status") in OPEN_STATUSES),
            "follow_ups_due": len(due),
            "interventions_total": len(ivs),
            "recent": [staff_report_list_view(r) for r in rows[:5]],
            "trend_30_days": [{"date": d.isoformat(), "count": per_day.get(d, 0)} for d in days],
        }

    def _in_range(self, rows, date_from, date_to, status):
        out = []
        for r in rows:
            d = self._local_date(r.get("created_at"))
            if date_from and (not d or d.isoformat() < date_from):
                continue
            if date_to and (not d or d.isoformat() > date_to):
                continue
            if status and r.get("status") != status:
                continue
            out.append(r)
        return out

    def summary(self, date_from=None, date_to=None, status=None):
        rows = self._in_range(self.reports.all_reports(), date_from, date_to, status)
        by_status, by_cat, by_urg = (Counter(r.get(k) for r in rows) for k in ("status", "incident_category", "urgency_level"))
        return {
            "range": {"date_from": date_from, "date_to": date_to, "status": status},
            "total": len(rows),
            "by_status": {s: by_status.get(s, 0) for s in STATUSES},
            "by_category": {c: by_cat.get(c, 0) for c in CATEGORIES},
            "by_urgency": {u: by_urg.get(u, 0) for u in URGENCY_LEVELS},
            "anonymous_count": sum(1 for r in rows if r.get("is_anonymous")),
        }

    @staticmethod
    def _safe_cell(v):
        v = "" if v is None else str(v)
        return "'" + v if v[:1] in ("=", "+", "-", "@") else v  # CSV-injection guard

    def export_csv(self, date_from=None, date_to=None, status=None):
        """Minimised export: no names, contact details, narrative text, people or reference codes."""
        rows = self._in_range(self.reports.all_reports(), date_from, date_to, status)
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["report_id", "created_at", "incident_date", "category", "urgency", "status", "anonymous"])
        for r in rows:
            w.writerow([self._safe_cell(x) for x in (
                r["id"], r["created_at"].isoformat() if isinstance(r.get("created_at"), datetime) else "",
                r.get("incident_date"), r.get("incident_category"), r.get("urgency_level"),
                r.get("status"), "yes" if r.get("is_anonymous") else "no")])
        return buf.getvalue()
