from tests.base import AppTestCase, H


class AuthTests(AppTestCase):
    def test_login_success_sets_httponly_strict_cookie(self):
        r = self.client.post("/api/auth/login", json={"email": "staff@test.local", "password": "correct-horse-1"}, headers=H)
        self.assertEqual(r.status_code, 200)
        cookie = r.headers["Set-Cookie"]
        self.assertIn("HttpOnly", cookie)
        self.assertIn("SameSite=Strict", cookie)
        self.assertNotIn("password", r.get_data(as_text=True))

    def test_bad_password_401_and_validation_400(self):
        r = self.client.post("/api/auth/login", json={"email": "staff@test.local", "password": "wrong"}, headers=H)
        self.assertEqual(r.status_code, 401)
        self.assertEqual(self.client.post("/api/auth/login", json={"email": "bad"}, headers=H).status_code, 400)

    def test_login_requires_csrf_header(self):
        self.assertEqual(self.client.post("/api/auth/login", json={"email": "staff@test.local", "password": "correct-horse-1"}).status_code, 403)

    def test_login_rate_limited(self):
        self.app.config.update(RATELIMIT_ENABLED=True, RL_LOGIN=(2, 60))
        s = [self.client.post("/api/auth/login", json={"email": "staff@test.local", "password": "nope"}, headers=H).status_code for _ in range(3)]
        self.assertEqual(s, [401, 401, 429])

    def test_authenticated_supabase_user_without_staff_record_is_denied(self):
        self.fauth.add_account("stranger@test.local", "correct-horse-1", "uid-x")
        r = self.client.post("/api/auth/login", json={"email": "stranger@test.local", "password": "correct-horse-1"}, headers=H)
        self.assertEqual(r.status_code, 403)

    def test_inactive_user_cannot_login_or_use_existing_session(self):
        c = self.login("staff2@test.local")
        self.db.store["users"]["staff2"]["active"] = False
        self.assertEqual(c.get("/api/reports").status_code, 403)
        r = self.client.post("/api/auth/login", json={"email": "staff2@test.local", "password": "correct-horse-1"}, headers=H)
        self.assertEqual(r.status_code, 403)

    def test_protected_routes_require_auth(self):
        for path in ("/api/reports", "/api/interventions", "/api/dashboard/stats", "/api/reports/summary",
                     "/api/auth/me", "/api/users", "/api/staff-directory", "/api/reports/export"):
            self.assertEqual(self.client.get(path).status_code, 401, path)

    def test_tampered_cookie_rejected(self):
        self.client.set_cookie("safespace_session", "cookie-attacker")
        self.assertEqual(self.client.get("/api/reports").status_code, 401)

    def test_logout_clears_cookie(self):
        c = self.login()
        r = c.post("/api/auth/logout", headers=H)
        self.assertEqual(r.status_code, 200)
        self.assertIn("safespace_session=;", r.headers["Set-Cookie"])

    def test_role_based_access_to_user_management(self):
        staff, admin = self.login("staff@test.local"), self.login("admin@test.local")
        self.assertEqual(staff.get("/api/users").status_code, 403)
        self.assertEqual(admin.get("/api/users").status_code, 200)
        self.assertEqual(staff.get("/api/staff-directory").status_code, 200)
        body = staff.get("/api/staff-directory").get_data(as_text=True)
        self.assertNotIn("@test.local", body)  # directory exposes no emails

    def test_admin_creates_and_deactivates_staff(self):
        admin = self.login("admin@test.local")
        r = admin.post("/api/users", json={"display_name": "New Staff", "email": "new@test.local",
                       "password": "a-long-password-1", "role": "guidance_staff"}, headers=H)
        self.assertEqual(r.status_code, 201)
        self.assertNotIn("password", r.get_data(as_text=True))
        for doc in self.db.store["users"].values():
            self.assertNotIn("password", doc)               # never stored in the database
        dup = admin.post("/api/users", json={"display_name": "Dup", "email": "new@test.local",
                         "password": "a-long-password-1", "role": "guidance_staff"}, headers=H)
        self.assertEqual(dup.status_code, 409)
        uid = r.get_json()["data"]["user_id"]
        self.assertEqual(admin.put(f"/api/users/{uid}", json={"active": False}, headers=H).status_code, 200)
        self.assertIn(uid, self.fauth.revoked)
        self.assertEqual(admin.put("/api/users/admin1", json={"active": False}, headers=H).status_code, 409)
        self.assertEqual(admin.put("/api/users/ghost", json={"active": False}, headers=H).status_code, 404)

    def test_profile_update_only_display_name(self):
        c = self.login()
        self.assertEqual(c.put("/api/auth/me", json={"display_name": "Renamed Staff"}, headers=H).status_code, 200)
        self.assertEqual(c.put("/api/auth/me", json={"role": "admin"}, headers=H).status_code, 400)
        self.assertEqual(self.db.store["users"]["staff1"]["role"], "guidance_staff")
