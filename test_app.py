"""
Automated Integration and Unit Test Suite for FocusLoop
Tests Flask endpoints, database transactions, analysis engine, and recovery algorithms.
"""

import unittest
import json
from app import app
import database
import analyzer

class FocusLoopTestCase(unittest.TestCase):
    def setUp(self):
        app.config["TESTING"] = True
        app.config["WTF_CSRF_ENABLED"] = False
        self.client = app.test_client()
        database.init_db()
        self.demo_user_id = database.seed_demo_user_if_needed()

    def test_01_login_page_renders(self):
        response = self.client.get("/login")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"FocusLoop", response.data)
        self.assertIn(b"Instant Demo Student Access", response.data)

    def test_02_demo_login_flow(self):
        response = self.client.get("/demo-login", follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Productivity Dashboard", response.data)
        self.assertIn(b"Focus Study Time", response.data)

    def test_03_dashboard_view(self):
        with self.client.session_transaction() as sess:
            sess["user_id"] = self.demo_user_id
            sess["username"] = "student"
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"FocusLoop Recovery Journey", response.data)
        self.assertIn(b"weeklyProgressBarChart", response.data)
        self.assertIn(b"distractionDoughnutChart", response.data)

    def test_04_timer_view_and_api(self):
        with self.client.session_transaction() as sess:
            sess["user_id"] = self.demo_user_id
            sess["username"] = "student"
        
        # Test timer page
        response = self.client.get("/timer")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"timer-progress-ring", response.data)

        # Test session logging API
        api_res = self.client.post("/api/timer/session", json={
            "duration_minutes": 25,
            "status": "completed",
            "notes": "Automated unit test session"
        })
        self.assertEqual(api_res.status_code, 200)
        data = json.loads(api_res.data)
        self.assertTrue(data["success"])
        self.assertIn("session_id", data)

    def test_05_screentime_automated_view_and_sync(self):
        with self.client.session_transaction() as sess:
            sess["user_id"] = self.demo_user_id
            sess["username"] = "student"

        # Automated screen-time view renders without manual entry form
        res = self.client.get("/screentime")
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"Automated Device Sync", res.data)
        self.assertNotIn(b"Log screen time", res.data)

        # Manual POST to /screentime is removed (405 Method Not Allowed)
        post_res = self.client.post("/screentime", data={"total_hours": "1.5"})
        self.assertEqual(post_res.status_code, 405)

        # Automated device sync works
        sync_res = self.client.post("/api/device/sync", json={"elapsed_seconds": 15})
        self.assertEqual(sync_res.status_code, 200)
        self.assertTrue(json.loads(sync_res.data)["success"])

    def test_06_distractions_automated_view(self):
        with self.client.session_transaction() as sess:
            sess["user_id"] = self.demo_user_id
            sess["username"] = "student"

        res = self.client.get("/distractions")
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"Automated Distraction Detector", res.data)

        # Manual POST to /distractions is removed (405 Method Not Allowed)
        post_res = self.client.post("/distractions", data={"reason": "manual"})
        self.assertEqual(post_res.status_code, 405)

    def test_07_analytics_and_api(self):
        with self.client.session_transaction() as sess:
            sess["user_id"] = self.demo_user_id
            sess["username"] = "student"

        response = self.client.get("/analytics")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Distraction Pattern Analyzer", response.data)

        # API check
        api_res = self.client.get("/api/analytics")
        self.assertEqual(api_res.status_code, 200)
        data = json.loads(api_res.data)
        self.assertTrue(data["success"])
        self.assertIn("category_percentages", data["data"])
        self.assertIn("Social Media", data["data"]["category_percentages"])

    def test_08_recovery_engine_and_recommendations(self):
        with self.client.session_transaction() as sess:
            sess["user_id"] = self.demo_user_id
            sess["username"] = "student"

        response = self.client.get("/recommendations")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Focus Recovery Engine", response.data)

        # Trigger recovery generation API
        api_res = self.client.post("/api/recommendations/generate")
        self.assertEqual(api_res.status_code, 200)
        data = json.loads(api_res.data)
        self.assertTrue(data["success"])
        self.assertIsInstance(data["strategies"], list)

    def test_09_weekly_report(self):
        with self.client.session_transaction() as sess:
            sess["user_id"] = self.demo_user_id
            sess["username"] = "student"

        response = self.client.get("/report")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Weekly Consistency & Progress Report", response.data)
        self.assertIn(b"reportWeeklyBarChart", response.data)
        self.assertIn(b"reportDoughnutChart", response.data)

    def test_10_digital_wellbeing_auto_blocker(self):
        # Create an isolated test user so demo data does not interfere
        username = "blocker_test_user"
        conn = database.get_db_connection()
        conn.execute("DELETE FROM users WHERE username = ?", (username,))
        conn.commit()
        conn.close()

        created = database.create_user(username, "secret123")
        test_uid = created["id"]

        try:
            with self.client.session_transaction() as sess:
                sess["user_id"] = test_uid
                sess["username"] = username

            # 1. Blocker page renders
            page_res = self.client.get("/blocker")
            self.assertEqual(page_res.status_code, 200)
            self.assertIn(b"Digital Wellbeing Auto-Blocker", page_res.data)

            # 2. Set user time limits: Instagram (30 min), YouTube (60 min)
            lim_res = self.client.post("/api/blocker/limits", json={
                "app_name": "Instagram",
                "app_category": "Social Media",
                "daily_limit_minutes": 30
            })
            self.assertEqual(lim_res.status_code, 200)
            lim_data = json.loads(lim_res.data)
            self.assertTrue(lim_data["success"])
            insta_limit_id = lim_data["limit_id"]

            self.client.post("/api/blocker/limits", json={
                "app_name": "YouTube",
                "app_category": "Entertainment",
                "daily_limit_minutes": 60
            })

            # 3. Sync Digital Wellbeing usage below limit (20m Instagram, 25m YouTube)
            sync_low = self.client.post("/api/digital-wellbeing/sync", json={
                "apps": [
                    {"app_name": "Instagram", "minutes": 20},
                    {"app_name": "YouTube", "minutes": 25}
                ]
            })
            self.assertEqual(sync_low.status_code, 200)
            low_data = json.loads(sync_low.data)
            self.assertEqual(low_data["blocked_count"], 0)

            # 4. Sync automated device Digital Wellbeing telemetry exceeding Instagram limit (45m Instagram) -> Auto-Blocked!
            sync_high = self.client.post("/api/device/sync", json={
                "apps": [
                    {"app_name": "Instagram", "minutes": 45},
                    {"app_name": "YouTube", "minutes": 30}
                ]
            })
            self.assertEqual(sync_high.status_code, 200)
            high_data = json.loads(sync_high.data)
            self.assertEqual(high_data["blocked_count"], 1)
            self.assertEqual(high_data["blocked_apps"][0]["app_name"], "Instagram")

            # Verify blocker page renders auto-blocked status without manual usage form
            blocker_page = self.client.get("/blocker")
            self.assertEqual(blocker_page.status_code, 200)
            self.assertIn(b"Auto-Blocked", blocker_page.data)
            self.assertNotIn(b"Minutes used today", blocker_page.data)

            # 5. Export JSON and hosts rules include instagram.com
            export_res = self.client.get("/api/blocker/export")
            self.assertEqual(export_res.status_code, 200)
            export_data = json.loads(export_res.data)
            self.assertIn("instagram.com", export_data["blocked_domains"])

            hosts_res = self.client.get("/api/blocker/export?format=hosts")
            self.assertEqual(hosts_res.status_code, 200)
            self.assertIn(b"0.0.0.0 instagram.com", hosts_res.data)

            # 6. Toggle limit off -> automatically unblocks
            toggle_res = self.client.post(f"/api/blocker/limits/{insta_limit_id}/toggle")
            self.assertEqual(toggle_res.status_code, 200)
            toggle_data = json.loads(toggle_res.data)
            self.assertFalse(toggle_data["is_enabled"])
            self.assertEqual(toggle_data["blocked_count"], 0)
        finally:
            conn = database.get_db_connection()
            conn.execute("DELETE FROM users WHERE username = ?", (username,))
            conn.commit()
            conn.close()

    def test_11_privacy_policy_and_firebase_endpoints(self):
        # Privacy policy accessible without login
        pub_res = self.client.get("/privacy")
        self.assertEqual(pub_res.status_code, 200)
        self.assertIn(b"FocusLoop Privacy Policy", pub_res.data)

        # Firebase auth endpoint validates missing/invalid token
        bad_auth = self.client.post("/api/auth/firebase", json={})
        self.assertEqual(bad_auth.status_code, 400)

        # Logged-in Firebase status & snapshot sync
        with self.client.session_transaction() as sess:
            sess["user_id"] = self.demo_user_id
            sess["username"] = "student"

        status_res = self.client.get("/api/firebase/status")
        self.assertEqual(status_res.status_code, 200)
        status_data = json.loads(status_res.data)
        self.assertTrue(status_data["success"])
        self.assertIn("configured", status_data)

        sync_res = self.client.post("/api/firebase/sync")
        self.assertEqual(sync_res.status_code, 200)
        sync_data = json.loads(sync_res.data)
        self.assertTrue(sync_data["success"])
        self.assertIn("snapshot", sync_data)

    def test_12_single_task_agents_and_notifications(self):
        with self.client.session_transaction() as sess:
            sess["user_id"] = self.demo_user_id
            sess["username"] = "student"

        # Agents hub renders
        hub_res = self.client.get("/agents")
        self.assertEqual(hub_res.status_code, 200)
        self.assertIn(b"Single-Task Agents", hub_res.data)

        # Run each single-task agent individually
        for key in [
            "focus_coach",
            "screentime_auditor",
            "app_blocker",
            "distraction_guard",
            "recovery_strategist",
            "weekly_reporter",
            "notification_dispatcher",
        ]:
            res = self.client.post(f"/api/agents/{key}/run")
            self.assertEqual(res.status_code, 200)
            payload = json.loads(res.data)
            self.assertTrue(payload["success"])
            self.assertEqual(payload["result"]["agent_key"], key)

        # Unknown agent returns 404
        unknown_res = self.client.post("/api/agents/nonexistent_agent/run")
        self.assertEqual(unknown_res.status_code, 404)

        # Notification test, fetch, and mark read
        test_notif = self.client.post("/api/notifications/test")
        self.assertEqual(test_notif.status_code, 200)
        self.assertGreaterEqual(json.loads(test_notif.data)["unread_count"], 1)

        list_notif = self.client.get("/api/notifications")
        self.assertEqual(list_notif.status_code, 200)
        self.assertTrue(len(json.loads(list_notif.data)["notifications"]) >= 1)

        read_res = self.client.post("/api/notifications/read", json={})
        self.assertEqual(read_res.status_code, 200)
        self.assertEqual(json.loads(read_res.data)["unread_count"], 0)

    def test_13_device_sync_status_and_toggle(self):
        with self.client.session_transaction() as sess:
            sess["user_id"] = self.demo_user_id
            sess["username"] = "student"

        status_res = self.client.get("/api/device/status")
        self.assertEqual(status_res.status_code, 200)
        status_data = json.loads(status_res.data)
        self.assertTrue(status_data["success"])
        self.assertIn("state", status_data)

        # Toggle auto-sync off and back on
        t1 = self.client.post("/api/device/toggle")
        self.assertEqual(t1.status_code, 200)
        self.assertFalse(json.loads(t1.data)["auto_sync_enabled"])

        t2 = self.client.post("/api/device/toggle")
        self.assertEqual(t2.status_code, 200)
        self.assertTrue(json.loads(t2.data)["auto_sync_enabled"])


if __name__ == "__main__":
    unittest.main()
