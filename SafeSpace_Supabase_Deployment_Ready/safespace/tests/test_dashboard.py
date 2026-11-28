from tests.base import AppTestCase, H


class DashboardTests(AppTestCase):
    def test_stats_reflect_real_data(self):
        self.submit(submission_key="a" * 20, urgency_level="high")
        self.submit(submission_key="b" * 20)
        rid = self.report_id_for(self.submit(submission_key="c" * 20)["reference_code"])
        c = self.login()
        c.put(f"/api/reports/{rid}", json={"status": "resolved"}, headers=H)
        c.post("/api/interventions", json={"report_id": rid, "action_type": "check_in", "action_notes": "note",
               "action_date": "2026-11-01", "next_follow_up_date": "2026-11-02"}, headers=H)
        d = c.get("/api/dashboard/stats").get_json()["data"]
        self.assertEqual(d["total"], 3)
        self.assertEqual(d["by_status"]["new"], 2)
        self.assertEqual(d["by_status"]["resolved"], 1)
        self.assertEqual(d["high_urgency_open"], 1)
        self.assertEqual(d["follow_ups_due"], 1)
        self.assertEqual(len(d["recent"]), 3)
        self.assertEqual(len(d["trend_30_days"]), 30)
        self.assertEqual(sum(x["count"] for x in d["trend_30_days"]), 3)
        self.assertNotIn("description", d["recent"][0])

    def test_empty_database_stats(self):
        d = self.login().get("/api/dashboard/stats").get_json()["data"]
        self.assertEqual((d["total"], d["recent"]), (0, []))

    def test_summary_and_export_are_minimised(self):
        self.submit(incident_category="physical")
        c = self.login()
        s = c.get("/api/reports/summary").get_json()["data"]
        self.assertEqual((s["total"], s["by_category"]["physical"]), (1, 1))
        self.assertEqual(c.get("/api/reports/summary?date_from=2999-01-01").get_json()["data"]["total"], 0)
        self.assertEqual(c.get("/api/reports/summary?date_from=bad").status_code, 400)
        csv_text = c.get("/api/reports/export").get_data(as_text=True)
        self.assertIn("report_id,created_at", csv_text)
        for private in ("Sample Student", "Sample description", "SS-", "Hallway"):
            self.assertNotIn(private, csv_text)
