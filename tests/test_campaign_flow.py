"""Isolated API regression tests; no SMTP server or production database needed."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, create_engine, select

from backend.app.database import get_session
from backend.app.main import app
from backend.app.models import Event, EventType, Recipient
from backend.app import auth
from backend.app.models import Session as LoginSession

TEST_PASSWORD = "test-only-password-1234"


class CampaignFlowTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix="mailphish-test-")
        path = (Path(self.directory.name) / "test.db").as_posix()
        self.engine = create_engine(f"sqlite:///{path}")
        SQLModel.metadata.create_all(self.engine)

        def session_override():
            with Session(self.engine) as session:
                yield session

        app.dependency_overrides[get_session] = session_override
        self.auth_engine = patch("backend.app.auth.engine", self.engine)
        self.auth_engine.start()
        self.environment = patch.dict(os.environ, {"ADMIN_EMAIL": "admin@example.com", "ADMIN_PASSWORD": TEST_PASSWORD})
        self.environment.start()
        auth._login_attempts.clear()
        self.startup = patch("backend.app.main.init_db")
        self.startup.start()
        self.client = TestClient(app)
        self.client.__enter__()
        self.addCleanup(self.cleanup)
        self.assertEqual(self.login().status_code, 200)

    def login(self, password=TEST_PASSWORD):
        return self.client.post("/api/auth/login", json={"email": "admin@example.com", "password": password})

    def cleanup(self):
        self.client.__exit__(None, None, None)
        self.startup.stop()
        self.auth_engine.stop()
        self.environment.stop()
        app.dependency_overrides.clear()
        self.engine.dispose()
        self.directory.cleanup()

    def campaign(self, scenario="01-microsoft-account-alert"):
        response = self.client.post("/api/v1/campaigns", json={
            "name": "Regression test",
            "file_path": f"templates/emails/{scenario}.html",
            "recipients": [
                {"name": "Alice", "email": "alice@example.com"},
                {"name": "Bob", "email": "bob@example.com"},
            ],
        })
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()

    def click(self, recipient):
        return self.client.get("/c/" + recipient["tracking_token"], follow_redirects=False)

    def summary(self, campaign):
        response = self.client.get(f"/api/v1/campaigns/{campaign['id']}/summary")
        self.assertEqual(response.status_code, 200)
        return response.json()

    def test_partial_send_and_repeated_clicks_count_unique_sent_recipients(self):
        campaign = self.campaign()
        alice, bob = campaign["recipients"]
        with patch("backend.app.routers.campaigns.send_email", side_effect=[None, OSError("SMTP rejected")]):
            response = self.client.post(f"/api/v1/campaigns/{campaign['id']}/send")
        self.assertEqual(response.status_code, 200)
        self.assertEqual((response.json()["sent"], response.json()["failed"]), (1, 1))
        for recipient in [alice, alice, bob]:
            self.click(recipient)
        summary = self.summary(campaign)
        self.assertEqual((summary["emails_sent"], summary["total_clicks"], summary["click_through_rate"]), (1, 1, 100))
        with Session(self.engine) as session:
            self.assertFalse(session.get(Recipient, bob["id"]).clicked)
            events = session.exec(select(Event).where(Event.type == EventType.clicked)).all()
            self.assertEqual(len(events), 2)
        with patch("backend.app.routers.campaigns.send_email") as send:
            self.client.post(f"/api/v1/campaigns/{campaign['id']}/send")
            self.client.post(f"/api/v1/campaigns/{campaign['id']}/send")
            self.assertEqual(send.call_count, 1)
            self.assertEqual(send.call_args.kwargs["to_email"], bob["email"])
        self.assertEqual(self.summary(campaign)["click_through_rate"], 50)

    def test_unsent_and_unknown_tokens_do_not_record_clicks(self):
        campaign = self.campaign()
        for token in [campaign["recipients"][0]["tracking_token"], "unknown-token"]:
            response = self.client.get("/c/" + token, follow_redirects=False)
            self.assertEqual(response.status_code, 302)
            self.assertEqual(urlsplit(response.headers["location"]).path, "/exercise/demo")
            self.assertEqual(urlsplit(response.headers["location"]).query, "")
        self.assertEqual(self.summary(campaign)["click_through_rate"], 0)
        with Session(self.engine) as session:
            self.assertEqual(len(session.exec(select(Event)).all()), 0)

    def test_legacy_unsent_click_is_excluded_from_summary_and_list(self):
        campaign = self.campaign()
        with Session(self.engine) as session:
            recipient = session.get(Recipient, campaign["recipients"][0]["id"])
            recipient.clicked = True
            session.add(recipient)
            session.commit()
        self.assertEqual(self.summary(campaign)["total_clicks"], 0)
        self.assertEqual(self.client.get("/api/v1/campaigns").json()[0]["total_clicks"], 0)

    def test_redirect_selects_the_campaign_scenario_and_keeps_token_private(self):
        for scenario in ["01-microsoft-account-alert", "04-dhl-delivery"]:
            campaign = self.campaign(scenario)
            with patch("backend.app.routers.campaigns.send_email"):
                self.client.post(f"/api/v1/campaigns/{campaign['id']}/send")
            response = self.click(campaign["recipients"][0])
            location = response.headers["location"]
            self.assertNotIn(campaign["recipients"][0]["tracking_token"], location)
            query = parse_qs(urlsplit(location).query)
            self.assertEqual(query, {"file_path": [campaign["file_path"]]})
            debrief = self.client.get("/api/v1/debrief", params={"file_path": query["file_path"][0]})
            self.assertEqual(debrief.status_code, 200)
            self.assertEqual(debrief.json()["scenario_id"], scenario)
            self.assertTrue(debrief.json()["red_flags"])
            self.assertEqual(self.client.get(location).status_code, 200)

    def test_statistics_survive_new_connections_and_app_lifespan(self):
        campaign = self.campaign()
        with patch("backend.app.routers.campaigns.send_email"):
            self.client.post(f"/api/v1/campaigns/{campaign['id']}/send")
        self.click(campaign["recipients"][0])
        before = self.summary(campaign)
        self.engine.dispose()
        with TestClient(app) as restarted:
            restarted.cookies.update(self.client.cookies)
            after = restarted.get(f"/api/v1/campaigns/{campaign['id']}/summary").json()
        self.assertEqual(after, before)

    def test_anonymous_cannot_read_send_or_delete_but_can_open_learning(self):
        campaign = self.campaign()
        self.client.cookies.clear()
        for method, path in [
            ("GET", "/api/v1/campaigns"),
            ("GET", f"/api/v1/campaigns/{campaign['id']}"),
            ("POST", f"/api/v1/campaigns/{campaign['id']}/send"),
            ("DELETE", f"/api/v1/campaigns/{campaign['id']}"),
            ("POST", "/api/v1/send"),
            ("POST", "/api/v1/scenarios/render"),
            ("GET", "/api/v1/scenarios"),
            ("GET", "/api/v1/scenarios/inspect?file_path=" + campaign["file_path"]),
            ("GET", "/api/v1/analytics"),
            ("POST", "/api/v1/track-click"),
        ]:
            with self.subTest(path=path):
                self.assertEqual(self.client.request(method, path, json={}).status_code, 401)
        self.assertEqual(self.client.get("/api/health").status_code, 200)
        self.assertEqual(self.client.get("/exercise/demo").status_code, 200)
        self.assertEqual(self.client.get("/api/v1/debrief", params={"file_path": campaign["file_path"]}).status_code, 200)

    def test_login_password_cookie_hash_and_logout_revocation(self):
        self.assertEqual(self.login("wrong-password").status_code, 401)
        response = self.login()
        self.assertEqual(response.status_code, 200)
        self.assertIn("HttpOnly", response.headers["set-cookie"])
        self.assertIn("SameSite=strict", response.headers["set-cookie"])
        token = self.client.cookies.get(auth.COOKIE_NAME)
        with Session(self.engine) as session:
            saved = session.exec(select(LoginSession).where(LoginSession.token == auth.token_hash(token))).one()
            self.assertNotEqual(saved.token, token)
        self.assertEqual(self.client.post("/api/auth/logout").status_code, 204)
        self.client.cookies.set(auth.COOKIE_NAME, token)
        self.assertEqual(self.client.get("/api/auth/me").status_code, 401)

    def test_expired_session_is_rejected(self):
        from datetime import timedelta
        from backend.app.models import utcnow
        with Session(self.engine) as session:
            saved = session.exec(select(LoginSession)).one()
            saved.expires_at = utcnow() - timedelta(seconds=1)
            session.add(saved)
            session.commit()
        self.assertEqual(self.client.get("/api/v1/campaigns").status_code, 401)

    def test_cross_origin_login_logout_and_campaign_mutation_are_rejected(self):
        headers = {"Origin": "https://unrelated.example"}
        for path in ["/api/auth/login", "/api/auth/logout", "/api/v1/campaigns"]:
            self.assertEqual(self.client.post(path, headers=headers, json={}).status_code, 403)
        self.assertEqual(self.client.get("/api/auth/me").status_code, 200)

    def test_login_attempts_are_limited(self):
        auth._login_attempts.clear()
        for _ in range(10):
            self.assertEqual(self.login("wrong-password").status_code, 401)
        response = self.login("wrong-password")
        self.assertEqual(response.status_code, 429)
        self.assertEqual(response.headers["Retry-After"], "60")

    def test_password_change_invalidates_existing_sessions(self):
        changed = "changed-test-password-1234"
        with patch.dict(os.environ, {"ADMIN_PASSWORD": changed}):
            auth.initialize_admin()
        self.assertEqual(self.client.get("/api/auth/me").status_code, 401)
        self.assertEqual(self.login().status_code, 401)
        self.assertEqual(self.login(changed).status_code, 200)

    def test_https_uses_secure_cookie(self):
        with patch("backend.app.auth.BASE_URL", "https://training.example"):
            response = self.login()
        self.assertIn("Secure", response.headers["set-cookie"])


class TemplateParserTests(unittest.TestCase):
    def test_sender_drops_the_authors_note_in_parentheses(self):
        from backend.app.parser import TemplateParser

        scenario = TemplateParser.load_scenario("templates/emails/01-microsoft-account-alert.html")
        self.assertEqual(
            scenario.sender,
            "Microsoft account team <account-security-noreply@micr0soft-verify.example>",
        )


if __name__ == "__main__":
    unittest.main()
