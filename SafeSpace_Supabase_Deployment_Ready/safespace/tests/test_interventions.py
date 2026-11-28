from tests.base import AppTestCase, H


def iv(report_id, **o):
    d = {"report_id": report_id, "action_type": "counseling_session", "action_notes": "Private staff note",
         "action_date": "2026-11-20", "next_follow_up_date": "2026-11-27"}
    d.update(o)
    return d


class InterventionTests(AppTestCase):
    def setUp(self):
        super().setUp()
        self.code = self.submit()["reference_code"]
        self.rid = self.report_id_for(self.code)
        self.c = self.login("staff@test.local")

    def test_crud_linked_to_report(self):
        r = self.c.post("/api/interventions", json=iv(self.rid), headers=H)
        self.assertEqual(r.status_code, 201)
        d = r.get_json()["data"]
        self.assertEqual((d["report_id"], d["handled_by_user_id"], d["handled_by_name"]), (self.rid, "staff1", "Staff One"))
        iid = d["intervention_id"]
        self.assertEqual(self.c.get(f"/api/interventions/{iid}").status_code, 200)
        self.assertEqual(len(self.c.get(f"/api/interventions?report_id={self.rid}").get_json()["data"]["items"]), 1)
        u = self.c.put(f"/api/interventions/{iid}", json={"action_notes": "Updated note"}, headers=H)
        self.assertEqual(u.get_json()["data"]["action_notes"], "Updated note")
        self.assertEqual(self.c.delete(f"/api/interventions/{iid}", headers=H).status_code, 200)
        self.assertEqual(self.c.get(f"/api/interventions/{iid}").status_code, 404)

    def test_requires_valid_report(self):
        self.assertEqual(self.c.post("/api/interventions", json=iv("ghost"), headers=H).status_code, 404)
        self.assertEqual(self.c.post("/api/interventions", json=iv(None), headers=H).status_code, 400)

    def test_validation(self):
        self.assertEqual(self.c.post("/api/interventions", json=iv(self.rid, action_type="x"), headers=H).status_code, 400)
        self.assertEqual(self.c.post("/api/interventions", json=iv(self.rid, action_notes=""), headers=H).status_code, 400)
        self.assertEqual(self.c.post("/api/interventions", json=iv(self.rid, next_follow_up_date="2026-11-01"), headers=H).status_code, 400)
        self.assertEqual(self.c.post("/api/interventions", json=iv(self.rid, action_date="nope"), headers=H).status_code, 400)

    def test_staff_only_not_public(self):
        self.c.post("/api/interventions", json=iv(self.rid), headers=H)
        anon = self.client
        self.assertEqual(anon.get("/api/interventions").status_code, 401)
        self.assertEqual(anon.post("/api/interventions", json=iv(self.rid), headers=H).status_code, 401)
        status = anon.post("/api/report-status", json={"reference_code": self.code}).get_data(as_text=True)
        self.assertNotIn("Private staff note", status)

    def test_staff_cannot_edit_others_actions_but_admin_can(self):
        iid = self.c.post("/api/interventions", json=iv(self.rid), headers=H).get_json()["data"]["intervention_id"]
        other = self.login("staff2@test.local")
        self.assertEqual(other.put(f"/api/interventions/{iid}", json={"action_notes": "x y z"}, headers=H).status_code, 403)
        self.assertEqual(other.delete(f"/api/interventions/{iid}", headers=H).status_code, 403)
        self.assertEqual(self.login("admin@test.local").put(f"/api/interventions/{iid}", json={"action_notes": "ok ok"}, headers=H).status_code, 200)

    def test_missing_intervention_404(self):
        self.assertEqual(self.c.put("/api/interventions/zzz", json={"action_notes": "abc"}, headers=H).status_code, 404)
        self.assertEqual(self.c.delete("/api/interventions/zzz", headers=H).status_code, 404)
