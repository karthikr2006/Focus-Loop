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

    def test_05_screentime_view_and_post(self):
        with self.client.session_transaction() as sess:
            sess["user_id"] = self.demo_user_id
            sess["username"] = "student"

        # Log new screen-time entry
        post_res = self.client.post("/screentime", data={
            "date": "2026-11-18",
            "total_hours": "1.5",
            "app_category": "Social Media",
            "notes": "Testing screen time submit"
        }, follow_redirects=True)
        self.assertEqual(post_res.status_code, 200)
        self.assertIn(b"Recorded 1.5 hrs for Social Media", post_res.data)

    def test_06_distractions_view_and_post(self):
        with self.client.session_transaction() as sess:
            sess["user_id"] = self.demo_user_id
            sess["username"] = "student"

        post_res = self.client.post("/distractions", data={
            "distraction_category": "Messaging",
            "reason": "Discord group ping during study block"
        }, follow_redirects=True)
        self.assertEqual(post_res.status_code, 200)
        self.assertIn(b"Distraction event logged", post_res.data)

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


if __name__ == "__main__":
    unittest.main()
