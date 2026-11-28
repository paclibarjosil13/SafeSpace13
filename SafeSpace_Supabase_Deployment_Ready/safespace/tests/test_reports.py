import json
from tests.base import AppTestCase, H, valid_report


class CreateTests(AppTestCase):
    def test_create_returns_safe_confirmation_only(self):
        data = self.submit()
        self.assertEqual(set(data), {"reference_code", "status", "submitted_at"})
        self.assertRegex(data["reference_code"], r"^SS-[A-Z2-9]{5}-[A-Z2-9]{5}$")
        self.assertEqual(data["status"], "new")
        self.assertEqual(len(self.db.store["bullying_reports"]), 1)

    def test_reference_codes_unique_and_non_sequential(self):
        codes = {self.submit(submission_key=f"key-{i:016d}")["reference_code"] for i in range(25)}
        self.assertEqual(len(codes), 25)

    def test_validation_errors_400(self):
        r = self.client.post("/api/reports", json={"reporter_type": "alien", "description": "short"})
        self.assertEqual(r.status_code, 400)
        errs = r.get_json()["errors"]
        for f in ("reporter_type", "incident_date", "incident_category", "description"):
            self.assertIn(f, errs)

    def test_future_and_bad_dates_rejected(self):
        for d in ("2999-01-01", "2024-13-45", "11/05/2026", "abc"):
            r = self.client.post("/api/reports", json=valid_report(incident_date=d))
            self.assertEqual(r.status_code, 400, d)

    def test_non_json_and_malformed_body(self):
        self.assertEqual(self.client.post("/api/reports", data="x", content_type="text/plain").status_code, 400)
        self.assertEqual(self.client.post("/api/reports", data="{bad", content_type="application/json").status_code, 400)
        self.assertEqual(self.client.post("/api/reports", json=[1, 2]).status_code, 400)

    def test_evidence_links_rejected(self):
        r = self.client.post("/api/reports", json=valid_report(evidence_file_metadata="see http://evil.example/x"))
        self.assertEqual(r.status_code, 400)

    def test_honeypot_rejected(self):
        self.assertEqual(self.client.post("/api/reports", json=valid_report(website="spam")).status_code, 400)

    def test_duplicate_submission_409(self):
        self.submit(submission_key="dup" + "x" * 20)
        r = self.client.post("/api/reports", json=valid_report(submission_key="dup" + "x" * 20))
        self.assertEqual(r.status_code, 409)
        self.assertEqual(len(self.db.store["bullying_reports"]), 1)

    def test_anonymous_does_not_require_or_store_name(self):
        self.submit(is_anonymous=True, reporter_name="Should Be Dropped")
        doc = next(iter(self.db.store["bullying_reports"].values()))
        self.assertTrue(doc["is_anonymous"])
        self.assertIsNone(doc["reporter_name"])
        self.assertIsNone(doc["reporter_contact"])  # nothing silently collected

    def test_anonymous_without_any_identity_fields_ok(self):
        d = valid_report(is_anonymous=True)
        d.pop("reporter_name")
        self.assertEqual(self.client.post("/api/reports", json=d).status_code, 201)

    def test_non_anonymous_requires_name(self):
        d = valid_report()
        d.pop("reporter_name")
        r = self.client.post("/api/reports", json=d)
        self.assertEqual(r.status_code, 400)
        self.assertIn("reporter_name", r.get_json()["errors"])

    def test_bad_contact_rejected(self):
        self.assertEqual(self.client.post("/api/reports", json=valid_report(reporter_contact="nope")).status_code, 400)

    def test_rate_limit_on_submission(self):
        self.app.config.update(RATELIMIT_ENABLED=True, RL_SUBMIT=(2, 60))
        codes = [self.client.post("/api/reports", json=valid_report(submission_key=f"rl-{i:018d}")).status_code for i in range(3)]
        self.assertEqual(codes, [201, 201, 429])


class StatusLookupTests(AppTestCase):
    def test_status_is_limited_and_safe(self):
        code = self.submit()["reference_code"]
        r = self.client.post("/api/report-status", json={"reference_code": code.lower()})
        self.assertEqual(r.status_code, 200)
        data = r.get_json()["data"]
        self.assertEqual(set(data), {"status", "message", "submitted_on", "last_updated_on"})
        blob = json.dumps(data)
        for secret in ("Sample", "description", "Hallway", "staff", "urgency"):
            self.assertNotIn(secret, blob)

    def test_invalid_and_unknown_codes_look_identical(self):
        a = self.client.post("/api/report-status", json={"reference_code": "garbage"})
        b = self.client.post("/api/report-status", json={"reference_code": "SS-AAAAA-BBBBB"})
        self.assertEqual((a.status_code, b.status_code), (404, 404))
        self.assertEqual(a.get_json()["message"], b.get_json()["message"])

    def test_status_lookup_rate_limited(self):
        self.app.config.update(RATELIMIT_ENABLED=True, RL_STATUS=(3, 60))
        codes = [self.client.post("/api/report-status", json={"reference_code": "SS-AAAAA-BBBBB"}).status_code for _ in range(4)]
        self.assertEqual(codes, [404, 404, 404, 429])

    def test_get_status_not_allowed_so_code_never_in_url(self):
        self.assertEqual(self.client.get("/api/report-status/SS-AAAAA-BBBBB").status_code, 404)


class StaffReadTests(AppTestCase):
    def test_public_cannot_list_or_read(self):
        code = self.submit()["reference_code"]
        rid = self.report_id_for(code)
        self.assertEqual(self.client.get("/api/reports").status_code, 401)
        self.assertEqual(self.client.get(f"/api/reports/{rid}").status_code, 401)
        self.assertEqual(self.client.put(f"/api/reports/{rid}", json={"status": "closed"}, headers=H).status_code, 401)
        self.assertEqual(self.client.delete(f"/api/reports/{rid}", headers=H).status_code, 401)
        self.assertEqual(self.client.get("/api/reports/export").status_code, 401)

    def test_list_filters_search_and_empty_state(self):
        a = self.submit(submission_key="a" * 20, incident_category="physical", urgency_level="high")
        self.submit(submission_key="b" * 20, incident_category="verbal")
        c = self.login()
        items = c.get("/api/reports").get_json()["data"]
        self.assertEqual(items["total"], 2)
        self.assertNotIn("description", items["items"][0])       # list view is minimised
        self.assertNotIn("reporter_name", items["items"][0])
        q = lambda s: c.get("/api/reports?" + s).get_json()["data"]
        self.assertEqual(q("category=physical")["total"], 1)
        self.assertEqual(q("urgency=high")["total"], 1)
        self.assertEqual(q("status=new")["total"], 2)
        self.assertEqual(q("status=closed")["total"], 0)
        self.assertEqual(q("q=" + a["reference_code"][3:8].lower())["total"], 1)
        self.assertEqual(q("date_from=2999-01-01")["total"], 0)
        self.assertEqual(c.get("/api/reports?status=bogus").status_code, 400)
        self.assertEqual(c.get("/api/reports?page=0").status_code, 400)

    def test_pagination(self):
        for i in range(5):
            self.submit(submission_key=f"p-{i:018d}")
        d = self.login().get("/api/reports?page=2&page_size=2").get_json()["data"]
        self.assertEqual((len(d["items"]), d["total"], d["total_pages"]), (2, 5, 3))

    def test_get_one_and_missing(self):
        rid = self.report_id_for(self.submit()["reference_code"])
        c = self.login()
        d = c.get(f"/api/reports/{rid}").get_json()["data"]
        self.assertEqual(d["reporter_name"], "Sample Student")
        self.assertNotIn("submission_key_hash", d)
        self.assertEqual(c.get("/api/reports/does-not-exist").status_code, 404)


class UpdateDeleteTests(AppTestCase):
    def setUp(self):
        super().setUp()
        self.code = self.submit()["reference_code"]
        self.other = self.submit(submission_key="o" * 20)["reference_code"]
        self.rid, self.other_id = self.report_id_for(self.code), self.report_id_for(self.other)

    def test_update_only_target_and_returns_record(self):
        c = self.login()
        r = c.put(f"/api/reports/{self.rid}", json={"status": "under_review", "assigned_staff_id": "staff2"}, headers=H)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.get_json()["data"]["status"], "under_review")
        self.assertEqual(self.db.store["bullying_reports"][self.other_id]["status"], "new")
        self.assertEqual(self.db.store["bullying_reports"][self.rid]["assigned_staff_id"], "staff2")
        self.assertEqual(self.client.post("/api/report-status", json={"reference_code": self.code}).get_json()["data"]["status"], "under_review")

    def test_update_validation_and_missing(self):
        c = self.login()
        self.assertEqual(c.put(f"/api/reports/{self.rid}", json={"status": "bogus"}, headers=H).status_code, 400)
        self.assertEqual(c.put(f"/api/reports/{self.rid}", json={"description": "tamper"}, headers=H).status_code, 400)
        self.assertEqual(c.put(f"/api/reports/{self.rid}", json={}, headers=H).status_code, 400)
        self.assertEqual(c.put(f"/api/reports/{self.rid}", json={"assigned_staff_id": "nobody"}, headers=H).status_code, 400)
        self.assertEqual(c.put("/api/reports/missing", json={"status": "closed"}, headers=H).status_code, 404)

    def test_csrf_header_required_for_changes(self):
        c = self.login()
        self.assertEqual(c.put(f"/api/reports/{self.rid}", json={"status": "closed"}).status_code, 403)

    def test_only_admin_can_delete(self):
        self.assertEqual(self.login("staff@test.local").delete(f"/api/reports/{self.rid}", headers=H).status_code, 403)
        self.assertIn(self.rid, self.db.store["bullying_reports"])
        r = self.login("admin@test.local").delete(f"/api/reports/{self.rid}", headers=H)
        self.assertEqual(r.status_code, 200)
        self.assertNotIn(self.rid, self.db.store["bullying_reports"])
        self.assertIn(self.other_id, self.db.store["bullying_reports"])
        self.assertEqual(self.login("admin@test.local").delete(f"/api/reports/{self.rid}", headers=H).status_code, 404)

    def test_delete_cascades_interventions(self):
        c = self.login("admin@test.local")
        c.post("/api/interventions", json={"report_id": self.rid, "action_type": "check_in",
               "action_notes": "talked", "action_date": "2026-11-20"}, headers=H)
        c.post("/api/interventions", json={"report_id": self.other_id, "action_type": "check_in",
               "action_notes": "talked", "action_date": "2026-11-20"}, headers=H)
        self.assertEqual(c.delete(f"/api/reports/{self.rid}", headers=H).get_json()["data"]["deleted_interventions"], 1)
        self.assertEqual(len(self.db.store["interventions"]), 1)


class ErrorHandlingTests(AppTestCase):
    def test_json_404_405_and_health(self):
        self.assertEqual(self.client.get("/api/nope").get_json()["success"], False)
        self.assertEqual(self.client.delete("/api/health").status_code, 405)
        self.assertEqual(self.client.get("/api/health").get_json(), {"status": "ok"})

    def test_500_hides_internals(self):
        self.app.config["PROPAGATE_EXCEPTIONS"] = False
        self.app.extensions["safespace"].reports.create = lambda *a, **k: 1 / 0
        r = self.client.post("/api/reports", json=valid_report())
        self.assertEqual(r.status_code, 500)
        self.assertNotIn("ZeroDivision", r.get_data(as_text=True))
        self.assertNotIn("Traceback", r.get_data(as_text=True))

    def test_security_headers(self):
        r = self.client.get("/api/health")
        self.assertIn("default-src 'self'", r.headers["Content-Security-Policy"])
        self.assertEqual(r.headers["X-Frame-Options"], "DENY")
