"""Collection A: users (staff/admin metadata). Passwords live only in Supabase Auth Auth."""
from supabase_config import SERVER_TIMESTAMP, FieldFilter  # noqa: F401
from services.auth_provider import AuthError
from utils.responses import ApiError

USERS = "users"


class UserService:
    def __init__(self, db, auth):
        self.db, self.auth = db, auth

    def get(self, uid):
        snap = self.db.collection(USERS).document(uid).get()
        if not snap.exists:
            return None
        d = snap.to_dict()
        d["id"] = snap.id
        return d

    def list(self, active_only=False):
        rows = []
        for s in self.db.collection(USERS).stream():
            d = s.to_dict()
            d["id"] = s.id
            if active_only and not d.get("active"):
                continue
            rows.append(d)
        rows.sort(key=lambda r: (r.get("display_name") or "").lower())
        return rows

    def create(self, data):
        try:
            uid = self.auth.create_user(data["email"], data["password"], data["display_name"])
        except AuthError as exc:
            raise ApiError(409, str(exc))
        self.db.collection(USERS).document(uid).set({
            "display_name": data["display_name"], "email": data["email"], "role": data["role"],
            "active": True, "created_at": SERVER_TIMESTAMP, "updated_at": SERVER_TIMESTAMP})
        return self.get(uid)

    def update(self, uid, changes, acting_user_id):
        if not self.get(uid):
            raise ApiError(404, "User not found.")
        if uid == acting_user_id and (changes.get("active") is False or changes.get("role") == "guidance_staff"):
            raise ApiError(409, "You cannot deactivate or demote your own account.")
        self.db.collection(USERS).document(uid).update({**changes, "updated_at": SERVER_TIMESTAMP})
        if changes.get("active") is False:
            try:
                self.auth.revoke_sessions(uid)
            except Exception:  # access is still blocked by the active flag
                pass
        return self.get(uid)

    def names(self, ids):
        return {i: (self.get(i) or {}).get("display_name") for i in set(ids) if i}
