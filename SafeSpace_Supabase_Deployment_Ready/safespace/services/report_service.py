"""Collection B: bullying_reports (main collection) - full CRUD + safe public lookups."""
import hashlib
import re
import secrets

from supabase_config import SERVER_TIMESTAMP, FieldFilter
from utils.privacy import public_status_view, public_submission_view
from utils.responses import ApiError

REPORTS, INTERVENTIONS = "bullying_reports", "interventions"
ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no 0/O/1/I: easier to copy by hand
CODE_RE = re.compile(r"^SS-[A-HJ-NP-Z2-9]{5}-[A-HJ-NP-Z2-9]{5}$")


def generate_reference_code():
    """~50 bits of randomness from the OS CSPRNG: non-sequential and not guessable."""
    r = "".join(secrets.choice(ALPHABET) for _ in range(10))
    return f"SS-{r[:5]}-{r[5:]}"


def normalize_code(raw):
    if not isinstance(raw, str):
        return None
    c = re.sub(r"[^A-Za-z0-9]", "", raw).upper()
    if c.startswith("SS") and len(c) == 12:
        c = f"SS-{c[2:7]}-{c[7:]}"
    return c if CODE_RE.match(c) else None


def _eq(field, value):
    return FieldFilter(field, "==", value)


class ReportService:
    def __init__(self, db, users, max_scan=5000):
        self.db, self.users, self.max_scan = db, users, max_scan
        self.col = db.collection(REPORTS)

    # ---------- helpers ----------
    def _first(self, field, value):
        for s in self.col.where(filter=_eq(field, value)).limit(1).stream():
            d = s.to_dict()
            d["id"] = s.id
            return d
        return None

    def all_reports(self):
        out = []
        for s in self.col.limit(self.max_scan).stream():
            d = s.to_dict()
            d["id"] = s.id
            out.append(d)
        out.sort(key=lambda r: r.get("created_at") or 0, reverse=True)
        return out

    # ---------- CREATE ----------
    def create(self, data, submission_key=None):
        key_hash = hashlib.sha256(submission_key.encode()).hexdigest() if submission_key else None
        if key_hash and self._first("submission_key_hash", key_hash):
            raise ApiError(409, "This report was already submitted. Please keep the reference code you received.")
        for _ in range(5):
            code = generate_reference_code()
            if not self._first("reference_code", code):
                break
        else:
            raise ApiError(500, "Could not create the report. Please try again.")
        ref = self.col.document()
        ref.set({**data, "reference_code": code, "status": "new", "assigned_staff_id": None,
                 "submission_key_hash": key_hash, "created_at": SERVER_TIMESTAMP, "updated_at": SERVER_TIMESTAMP})
        return public_submission_view(ref.get().to_dict())

    # ---------- READ ----------
    def get(self, report_id):
        snap = self.col.document(report_id).get()
        if not snap.exists:
            raise ApiError(404, "Report not found.")
        d = snap.to_dict()
        d["id"] = snap.id
        return d

    def list(self, f, page, size):
        rows = self.all_reports()
        q = re.sub(r"[^A-Za-z0-9]", "", f.get("q") or "").upper()
        out = []
        for r in rows:
            if f.get("status") and r.get("status") != f["status"]:
                continue
            if f.get("category") and r.get("incident_category") != f["category"]:
                continue
            if f.get("urgency") and r.get("urgency_level") != f["urgency"]:
                continue
            if f.get("date_from") and (r.get("incident_date") or "") < f["date_from"]:
                continue
            if f.get("date_to") and (r.get("incident_date") or "") > f["date_to"]:
                continue
            if q and q not in re.sub(r"[^A-Za-z0-9]", "", r.get("reference_code", "")):
                continue
            out.append(r)
        total = len(out)
        start = (page - 1) * size
        return out[start:start + size], total

    # ---------- UPDATE ----------
    def update(self, report_id, changes):
        self.get(report_id)  # 404 if missing; only this document is touched
        staff_id = changes.get("assigned_staff_id")
        if staff_id:
            u = self.users.get(staff_id)
            if not u or not u.get("active"):
                raise ApiError(400, "Invalid assignee.", {"assigned_staff_id": "Choose an active staff member."})
        self.col.document(report_id).update({**changes, "updated_at": SERVER_TIMESTAMP})
        return self.get(report_id)

    # ---------- DELETE ----------
    def delete(self, report_id):
        self.get(report_id)
        batch = self.db.batch()
        count = 0
        for s in self.db.collection(INTERVENTIONS).where(filter=_eq("report_id", report_id)).stream():
            batch.delete(s.reference)
            count += 1
        batch.delete(self.col.document(report_id))
        batch.commit()
        return count

    # ---------- PUBLIC STATUS ----------
    def public_status(self, raw_code):
        code = normalize_code(raw_code)
        report = self._first("reference_code", code) if code else None
        if not report:  # same answer for malformed and unknown codes
            raise ApiError(404, "No report found for that reference code. Check the code and try again.")
        return public_status_view(report)
