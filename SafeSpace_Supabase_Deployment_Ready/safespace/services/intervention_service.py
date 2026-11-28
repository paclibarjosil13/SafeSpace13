"""Collection C: interventions - staff-only follow-up actions linked to a report."""
from supabase_config import SERVER_TIMESTAMP, FieldFilter
from utils.responses import ApiError

INTERVENTIONS, REPORTS = "interventions", "bullying_reports"


class InterventionService:
    def __init__(self, db, users, max_scan=5000):
        self.db, self.users, self.max_scan = db, users, max_scan
        self.col = db.collection(INTERVENTIONS)

    def _rows(self, query):
        out = []
        for s in query.stream():
            d = s.to_dict()
            d["id"] = s.id
            out.append(d)
        out.sort(key=lambda r: (r.get("action_date") or "", str(r.get("created_at") or "")), reverse=True)
        return out

    def list(self, report_id=None):
        q = self.col.where(filter=FieldFilter("report_id", "==", report_id)) if report_id else self.col.limit(self.max_scan)
        rows = self._rows(q)
        names = self.users.names([r.get("handled_by_user_id") for r in rows])
        return rows, names

    def get(self, intervention_id):
        s = self.col.document(intervention_id).get()
        if not s.exists:
            raise ApiError(404, "Intervention not found.")
        d = s.to_dict()
        d["id"] = s.id
        return d

    def create(self, data, user_id):
        if not self.db.collection(REPORTS).document(data["report_id"]).get().exists:
            raise ApiError(404, "The linked report does not exist.")
        ref = self.col.document()
        ref.set({**data, "handled_by_user_id": user_id, "created_at": SERVER_TIMESTAMP})
        return self.get(ref.id)

    def _check_owner(self, doc, user):
        if user["role"] != "admin" and doc.get("handled_by_user_id") != user["id"]:
            raise ApiError(403, "Only the staff member who recorded this action, or an admin, can change it.")

    def update(self, intervention_id, changes, user):
        doc = self.get(intervention_id)
        self._check_owner(doc, user)
        self.col.document(intervention_id).update(changes)
        return self.get(intervention_id)

    def delete(self, intervention_id, user):
        doc = self.get(intervention_id)
        self._check_owner(doc, user)
        self.col.document(intervention_id).delete()
