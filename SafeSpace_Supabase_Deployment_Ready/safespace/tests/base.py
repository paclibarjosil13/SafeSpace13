import unittest
from datetime import datetime, timedelta, timezone

from app import create_app
from tests.fakes import FakeAuth, FakeDB

H = {"X-Requested-With": "SafeSpace"}  # CSRF header sent by the real frontend


def valid_report(**over):
    data = {"reporter_type": "student", "is_anonymous": False, "reporter_name": "Sample Student",
            "incident_date": (datetime.now(timezone.utc) - timedelta(days=2)).date().isoformat(),
            "incident_category": "verbal", "description": "Sample description of what happened at school.",
            "incident_location": "Hallway", "urgency_level": "medium",
            "submission_key": "k" * 20}
    data.update(over)
    return data


class AppTestCase(unittest.TestCase):
    def setUp(self):
        self.db, self.fauth = FakeDB(), FakeAuth()
        self.app = create_app({"TESTING": True, "COOKIE_SECURE": False, "RATELIMIT_ENABLED": False},
                              db=self.db, auth_provider=self.fauth)
        self.client = self.app.test_client()
        self.add_user("admin1", "admin@test.local", "admin", "Admin One")
        self.add_user("staff1", "staff@test.local", "guidance_staff", "Staff One")
        self.add_user("staff2", "staff2@test.local", "guidance_staff", "Staff Two")

    def add_user(self, uid, email, role, name, active=True):
        self.fauth.add_account(email, "correct-horse-1", uid)
        self.db.store.setdefault("users", {})[uid] = {
            "display_name": name, "email": email, "role": role, "active": active,
            "created_at": datetime.now(timezone.utc), "updated_at": datetime.now(timezone.utc)}

    def login(self, email="staff@test.local"):
        c = self.app.test_client()
        r = c.post("/api/auth/login", json={"email": email, "password": "correct-horse-1"}, headers=H)
        self.assertEqual(r.status_code, 200, r.get_data(as_text=True))
        return c

    def submit(self, **over):
        r = self.client.post("/api/reports", json=valid_report(**over))
        self.assertEqual(r.status_code, 201, r.get_data(as_text=True))
        return r.get_json()["data"]

    def report_id_for(self, code):
        return next(i for i, d in self.db.store["bullying_reports"].items() if d["reference_code"] == code)
