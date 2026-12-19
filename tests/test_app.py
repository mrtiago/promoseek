import asyncio
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

# Configure before importing the app, so a real .env or session is never used.
_tmp = tempfile.TemporaryDirectory()
os.environ.update(TG_API_ID="", TG_API_HASH="", TG_BOT_TOKEN="", TG_CHAT_ID="",
                  PROMOSEEK_PASSWORD="", PROMOSEEK_DATA_DIR=_tmp.name)

from fastapi.testclient import TestClient  # noqa: E402
from telethon import errors  # noqa: E402

import app as web  # noqa: E402
import monitor as telegram  # noqa: E402
from config import Settings  # noqa: E402
from db import Database  # noqa: E402


def settings(**changes):
    values = dict(api_id=1, api_hash="x", bot_token="x", chat_id=42,
                  data_dir=Path(_tmp.name), password="")
    return Settings(**{**values, **changes})


class ApiTest(unittest.TestCase):
    def setUp(self):
        web.settings.db_path.unlink(missing_ok=True)
        self.client = self.enterContext(TestClient(web.app, base_url="http://localhost"))

    def add_group(self, name="canal"):
        self.client.post("/api/groups", json={"name": name})
        return self.client.get("/api/groups").json()[0]["id"]

    def test_page_and_status_explain_missing_settings(self):
        self.assertEqual(self.client.get("/").status_code, 200)
        status = self.client.get("/api/status").json()
        self.assertFalse(status["running"])
        self.assertIn("TG_API_ID", status["detail"])
        self.assertEqual(self.client.get("/api/my-groups").status_code, 503)

    def test_removing_group_removes_keywords(self):
        group = self.add_group("@canal")
        self.client.post(f"/api/groups/{group}/keywords", json={"keyword": " 5060Ti  16 -Radeon "})
        data = self.client.get("/api/groups").json()[0]
        self.assertEqual((data["name"], data["keywords"][0]["keyword"]), ("canal", "5060ti 16 -radeon"))
        self.client.delete(f"/api/groups/{group}")
        self.assertEqual(self.client.get("/api/status").json()["active_keywords"], 0)

    def test_invalid_input(self):
        group = self.add_group()
        url = f"/api/groups/{group}/keywords"
        self.assertEqual(self.client.post("/api/groups", json={"name": "canal"}).status_code, 409)
        self.assertEqual(self.client.post(url, json={"keyword": " "}).status_code, 400)
        self.assertEqual(self.client.post(url, json={"keyword": "-radeon"}).status_code, 400)
        self.assertEqual(self.client.post(url, json={"keyword": "tv"}).status_code, 200)
        self.assertEqual(self.client.post(url, json={"keyword": "tv"}).status_code, 409)
        self.assertEqual(self.client.post("/api/groups/99/keywords", json={"keyword": "tv"}).status_code, 404)

    def test_password(self):
        with patch.object(web, "settings", settings(password="sênha:1")):
            self.assertEqual(self.client.get("/").status_code, 401)
            self.assertEqual(self.client.delete("/api/matches").status_code, 401)
            self.assertEqual(self.client.get("/", auth=("x", "errada")).status_code, 401)
            self.assertEqual(self.client.get("/", headers={"Authorization": "Basic a"}).status_code, 401)
            self.assertEqual(self.client.get("/", auth=(b"x", "sênha:1".encode())).status_code, 200)
            self.assertEqual(self.client.get("/metrics").status_code, 200)


    def test_without_password_refuses_domain_names(self):
        for host, code in (("localhost:8888", 200), ("10.1.2.3:8888", 200), ("[::1]:8888", 200),
                           ("evil.example:8888", 403), ("127.0.0.1.evil.example", 403), ("", 403)):
            with self.subTest(host):
                self.assertEqual(self.client.get("/api/groups", headers={"Host": host}).status_code, code)


class DatabaseTest(unittest.TestCase):
    def test_upgrades_old_database_and_drops_orphans(self):
        path = Path(_tmp.name) / "old.db"
        Database(path).init()
        conn = sqlite3.connect(path)
        conn.execute("INSERT INTO groups VALUES (1, 'a', 1, '')")
        conn.execute("INSERT INTO keywords VALUES (1, 1, 'fica', 1, ''), (2, 9, 'orfa', 1, '')")
        conn.commit()
        conn.close()
        Database(path).init()
        with Database(path).connect() as conn:
            self.assertEqual([r["keyword"] for r in conn.execute("SELECT keyword FROM keywords")], ["fica"])


class MonitorTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        path = Path(_tmp.name) / "monitor-test.db"
        path.unlink(missing_ok=True)
        self.db = Database(path)
        self.db.init()
        self.manager = telegram.MonitorManager(settings(), self.db)
        with self.db.connect() as conn:
            conn.execute("INSERT INTO groups VALUES (1, 'Canal', 1, '')")
            conn.execute("INSERT INTO keywords VALUES (1, 1, '5060ti 16 -radeon', 1, '')")

    def event(self, text, username="canal"):
        chat = SimpleNamespace(username=username, title="Canal", id=77)
        return SimpleNamespace(message=SimpleNamespace(text=text, id=5), is_channel=True,
                               get_chat=AsyncMock(return_value=chat), sender=chat)

    async def test_notifies_and_records(self):
        self.manager.bot_client = AsyncMock()
        await self.manager.handle_message(self.event("RTX 5060 Ti 16GB"))
        await self.manager.handle_message(self.event("RTX 5060 Ti 16GB", username=None))
        await self.manager.handle_message(self.event("Radeon, igual a RTX 5060 Ti 16GB"))
        sent = [c.args for c in self.manager.bot_client.send_message.await_args_list]
        self.assertEqual([s[0] for s in sent], [42, 42])
        self.assertIn("https://t.me/canal/5", sent[0][1])
        self.assertIn("https://t.me/c/77/5", sent[1][1])
        with self.db.connect() as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM matches").fetchone()[0], 2)

    async def start_with(self, connect):
        with patch.object(self.manager, "_connect", connect), patch.object(telegram, "RETRY_DELAY", 0):
            await self.manager.start()
            await asyncio.wait_for(self.manager.tasks[0], 5)

    async def test_retries_until_network_is_ready(self):
        connect = AsyncMock(side_effect=[OSError("offline"), TimeoutError(), None])
        with self.assertLogs("monitor", "WARNING"):
            await self.start_with(connect)
        self.assertEqual(connect.await_count, 3)
        self.assertTrue(self.manager.running)
        self.assertEqual(self.manager.offline_reason(), "Reconnecting to Telegram...")
        await self.manager.stop()

    async def test_missing_login_stops_without_touching_the_session(self):
        connect = AsyncMock(side_effect=telegram.LoginNeeded)
        with self.assertLogs("monitor", "ERROR"):
            await self.start_with(connect)
        self.assertEqual(connect.await_count, 1)
        self.assertIn("login.py", self.manager.detail)

    async def test_unreachable_telegram_is_reported(self):
        attempts = []

        async def connect():
            attempts.append(self.manager.detail)
            if len(attempts) == 1:
                await asyncio.sleep(60)

        with patch.object(telegram, "CONNECT_TIMEOUT", 0.05), self.assertLogs("monitor", "WARNING"):
            await self.start_with(connect)
        self.assertEqual(attempts[1], "Could not reach Telegram")
        await self.manager.stop()

    async def test_failing_disconnect_does_not_stop_retries(self):
        self.manager.user_client = AsyncMock()
        self.manager.user_client.disconnect.side_effect = sqlite3.OperationalError("database is locked")
        with self.assertLogs("monitor", "ERROR"):
            await self.start_with(AsyncMock(side_effect=[OSError(), None]))
        self.assertTrue(self.manager.running)

    async def test_bad_credentials_stop_with_explanation(self):
        connect = AsyncMock(side_effect=errors.AccessTokenInvalidError(None))
        with self.assertLogs("monitor", "ERROR"):
            await self.start_with(connect)
        self.assertEqual(connect.await_count, 1)
        self.assertIn("rejected the credentials", self.manager.detail)


if __name__ == "__main__":
    unittest.main()
