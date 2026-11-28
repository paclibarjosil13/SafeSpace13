"""In-memory stand-ins for Supabase database and Auth. Tests NEVER touch real data."""
import copy
import itertools
from datetime import datetime, timezone

from supabase_config import SERVER_TIMESTAMP
from services.auth_provider import AuthError

_ids = itertools.count(1)


class FakeSnapshot:
    def __init__(self, ref, data):
        self.reference, self.id, self._data = ref, ref.id, data
        self.exists = data is not None

    def to_dict(self):
        return copy.deepcopy(self._data)


class FakeDocRef:
    def __init__(self, store, name, doc_id):
        self._store, self._name, self.id = store, name, doc_id

    @property
    def _col(self):
        return self._store.setdefault(self._name, {})

    def get(self):
        return FakeSnapshot(self, self._col.get(self.id))

    def set(self, data):
        self._col[self.id] = copy.deepcopy(self._resolve(data))

    def update(self, data):
        if self.id not in self._col:
            raise KeyError("document does not exist")
        self._col[self.id].update(copy.deepcopy(self._resolve(data)))

    def delete(self):
        self._col.pop(self.id, None)

    @staticmethod
    def _resolve(d):
        now = datetime.now(timezone.utc)
        return {k: (now if v is SERVER_TIMESTAMP else v) for k, v in d.items()}


class FakeQuery:
    def __init__(self, store, name, filters=(), n=None):
        self._store, self._name, self._filters, self._n = store, name, tuple(filters), n

    def document(self, doc_id=None):
        return FakeDocRef(self._store, self._name, doc_id or f"doc{next(_ids):06d}")

    def where(self, *args, filter=None):
        f = filter or args
        field, op, value = (f.field_path, f.op_string, f.value) if filter else f
        assert op == "==", "fake supports equality only"
        return FakeQuery(self._store, self._name, self._filters + ((field, value),), self._n)

    def limit(self, n):
        return FakeQuery(self._store, self._name, self._filters, n)

    def stream(self):
        out = []
        for doc_id, data in list(self._store.get(self._name, {}).items()):
            if all(data.get(f) == v for f, v in self._filters):
                out.append(FakeSnapshot(FakeDocRef(self._store, self._name, doc_id), data))
                if self._n and len(out) >= self._n:
                    break
        return iter(out)


class FakeBatch:
    def __init__(self):
        self._ops = []

    def delete(self, ref):
        self._ops.append(ref)

    def commit(self):
        for ref in self._ops:
            ref.delete()


class FakeDB:
    def __init__(self):
        self.store = {}

    def collection(self, name):
        return FakeQuery(self.store, name)

    def batch(self):
        return FakeBatch()


class FakeAuth:
    """accounts: email -> {password, uid}. Session cookie = 'cookie-<uid>'."""

    def __init__(self):
        self.accounts, self.revoked = {}, []

    def add_account(self, email, password, uid):
        self.accounts[email] = {"password": password, "uid": uid}

    def sign_in(self, email, password):
        acc = self.accounts.get(email)
        if not acc or acc["password"] != password:
            raise AuthError("Invalid email or password.")
        return {"uid": acc["uid"], "id_token": f"idtoken-{acc['uid']}"}

    def create_session_cookie(self, id_token):
        return "cookie-" + id_token.split("-", 1)[1]

    def verify_session_cookie(self, cookie):
        uid = cookie.split("-", 1)[1] if cookie.startswith("cookie-") else None
        if uid in self.revoked or uid not in {a["uid"] for a in self.accounts.values()}:
            raise AuthError("Session expired or invalid.")
        return {"uid": uid, "email": None}

    def create_user(self, email, password, display_name):
        if email in self.accounts:
            raise AuthError("An account with that email already exists.")
        uid = f"uid-{len(self.accounts) + 1}"
        self.add_account(email, password, uid)
        return uid

    def revoke_sessions(self, uid):
        self.revoked.append(uid)
