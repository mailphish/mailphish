"""Isolated API regression tests; no SMTP server or production database needed."""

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
        self.startup = patch("backend.app.main.init_db")
        self.startup.start()
        self.client = TestClient(app)
        self.client.__enter__()
        self.addCleanup(self.cleanup)

    def cleanup(self):
        self.client.__exit__(None, None, None)
        self.startup.stop()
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
            after = restarted.get(f"/api/v1/campaigns/{campaign['id']}/summary").json()
        self.assertEqual(after, before)


if __name__ == "__main__":
    unittest.main()
