"""Separate serializers so that private fields can never leak by accident.

  * public_*  - returned to reporters / anonymous visitors (minimal, safe)
  * staff_*   - returned only to authenticated, authorised staff
"""
from datetime import date, datetime

STATUS_MESSAGES = {
    "new": "Your report has been received and is waiting to be reviewed.",
    "under_review": "Your report is being reviewed by school staff.",
    "action_planned": "School staff have planned follow-up steps for this report.",
    "resolved": "School staff have recorded this report as resolved.",
    "closed": "This report has been closed.",
}


def ts_iso(value):
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return value if isinstance(value, str) else None


def public_submission_view(report):
    """Safe confirmation returned right after submitting. Shown once."""
    return {
        "reference_code": report["reference_code"],
        "status": report["status"],
        "submitted_at": ts_iso(report.get("created_at")),
    }


def public_status_view(report):
    """Limited status for the tracking page: no details, staff, urgency, notes or contact info."""
    created, updated = report.get("created_at"), report.get("updated_at")
    return {
        "status": report["status"],
        "message": STATUS_MESSAGES.get(report["status"], ""),
        "submitted_on": created.date().isoformat() if isinstance(created, datetime) else None,
        "last_updated_on": updated.date().isoformat() if isinstance(updated, datetime) else None,
    }


_LIST_FIELDS = ("reference_code", "incident_category", "incident_date", "urgency_level", "status",
                "is_anonymous", "assigned_staff_id", "reporter_type")


def staff_report_list_view(report):
    """Table row: deliberately excludes narrative text and reporter identity."""
    out = {k: report.get(k) for k in _LIST_FIELDS}
    out["report_id"] = report["id"]
    out["created_at"] = ts_iso(report.get("created_at"))
    return out


_DETAIL_FIELDS = ("reference_code", "reporter_type", "is_anonymous", "reporter_name", "reporter_contact",
                  "incident_date", "incident_location", "incident_category", "description", "people_involved",
                  "witness_details", "evidence_file_metadata", "urgency_level", "status", "assigned_staff_id")


def staff_report_view(report):
    out = {k: report.get(k) for k in _DETAIL_FIELDS}
    out["report_id"] = report["id"]
    out["created_at"] = ts_iso(report.get("created_at"))
    out["updated_at"] = ts_iso(report.get("updated_at"))
    return out  # submission_key_hash is never exposed


def intervention_view(doc, handled_by_name=None):
    out = {k: doc.get(k) for k in ("report_id", "handled_by_user_id", "action_type", "action_notes",
                                   "action_date", "next_follow_up_date")}
    out["intervention_id"] = doc["id"]
    out["handled_by_name"] = handled_by_name
    out["created_at"] = ts_iso(doc.get("created_at"))
    return out


def user_view(doc):
    out = {k: doc.get(k) for k in ("display_name", "email", "role", "active")}
    out["user_id"] = doc["id"]
    out["created_at"] = ts_iso(doc.get("created_at"))
    out["updated_at"] = ts_iso(doc.get("updated_at"))
    return out


def staff_directory_view(doc):
    """Minimal list used for the 'assign to' dropdown."""
    return {"user_id": doc["id"], "display_name": doc.get("display_name"), "role": doc.get("role")}
