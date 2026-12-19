"""Telegram side: reads channels with the user account and notifies through the bot."""

import asyncio
import logging
import os
from typing import Optional

from telethon import TelegramClient, errors, events

from config import Settings
from db import Database, now
from matching import matches

WATCHDOG_INTERVAL = 30      # seconds between checks
WATCHDOG_MAX_OFFLINE = 300  # seconds offline before exiting, so the supervisor restarts us
RETRY_DELAY = 30            # seconds between startup attempts
CONNECT_TIMEOUT = 60        # Telethon retries forever, so give up and report the reason

log = logging.getLogger(__name__)


def build_client(session: str, settings: Settings) -> TelegramClient:
    return TelegramClient(session, settings.api_id, settings.api_hash,
                          connection_retries=-1, retry_delay=5, auto_reconnect=True)


def message_link(username: str, channel_id: Optional[int], message_id: int) -> str:
    if username:
        return f"https://t.me/{username}/{message_id}"
    if channel_id:
        return f"https://t.me/c/{channel_id}/{message_id}"  # works for members only
    return ""


class MonitorManager:
    def __init__(self, settings: Settings, db: Database):
        self.settings = settings
        self.db = db
        self.user_client: Optional[TelegramClient] = None
        self.bot_client: Optional[TelegramClient] = None
        self.running = False
        self.detail = "Starting..."  # shown in the web page while offline
        self.tasks: list[asyncio.Task] = []

    def connected(self) -> bool:
        return bool(
            self.running
            and self.user_client and self.user_client.is_connected()
            and self.bot_client and self.bot_client.is_connected()
        )

    async def start(self):
        """Connect in the background so the web page can explain what is wrong."""
        missing = self.settings.missing()
        if missing:
            self.detail = "Missing settings: " + ", ".join(missing)
            log.error(self.detail)
            return
        self.tasks.append(asyncio.create_task(self._connect_until_ready()))

    async def _connect_until_ready(self):
        while True:
            delay = RETRY_DELAY
            try:
                if await asyncio.wait_for(self._connect(), CONNECT_TIMEOUT):
                    self.running = True
                    self.detail = ""
                    self.tasks.append(asyncio.create_task(self._watchdog()))
                    log.info("Telethon monitor started.")
                    return
                # No retry: reopening the session file would disturb login.py.
                self.detail = "Telegram login needed: stop Promoseek, run login.py and start it again"
                log.error(self.detail)
                await self._disconnect()
                return
            except TimeoutError:
                self.detail = "Could not reach Telegram"
            except (errors.ApiIdInvalidError, errors.AccessTokenInvalidError,
                    errors.AccessTokenExpiredError) as e:
                self.detail = f"Telegram rejected the credentials ({type(e).__name__})"
                log.error("%s. Fix the settings and restart.", self.detail)
                await self._disconnect()
                return
            except errors.FloodWaitError as e:
                delay = e.seconds + 1
                self.detail = f"Telegram asked to wait {delay}s"
            except Exception as e:
                log.exception("Startup failed")
                self.detail = f"Startup failed ({type(e).__name__})"
            log.warning("%s. Trying again in %ds.", self.detail, delay)
            await self._disconnect()
            await asyncio.sleep(delay)

    async def _connect(self) -> bool:
        self.user_client = build_client(self.settings.user_session, self.settings)
        await self.user_client.connect()
        # Not is_user_authorized(): it also says "no" on temporary Telegram errors.
        try:
            if await self.user_client.get_me() is None:
                return False
        except errors.AuthKeyError:
            return False
        self.bot_client = build_client(self.settings.bot_session, self.settings)
        await self.bot_client.start(bot_token=self.settings.bot_token)
        self.user_client.add_event_handler(self.handle_message, events.NewMessage())
        return True

    async def _watchdog(self):
        offline_since = None
        while True:
            await asyncio.sleep(WATCHDOG_INTERVAL)
            if self.connected():
                if offline_since is not None:
                    log.info("Watchdog: Telegram connection restored.")
                offline_since = None
                self.detail = ""
                continue
            current = asyncio.get_running_loop().time()
            if offline_since is None:
                offline_since = current
                self.detail = "Reconnecting to Telegram..."
                log.warning("Watchdog: Telegram client disconnected, waiting for reconnect...")
            elif current - offline_since >= WATCHDOG_MAX_OFFLINE:
                log.error("Watchdog: offline for %ds, exiting so the service restarts.",
                          int(current - offline_since))
                logging.shutdown()
                os._exit(1)

    async def handle_message(self, event):
        text = event.message.text or ""
        if not text:
            return

        chat = await event.get_chat()
        username = getattr(chat, "username", None) or ""
        title = getattr(chat, "title", None) or username

        for group_name, found in self._find_matches(username, title, text):
            sender = event.sender  # cached: a network request here could fail and lose the match
            sender_username = getattr(sender, "username", None)
            sender_name = (f"@{sender_username}" if sender_username
                           else getattr(sender, "first_name", None) or title or "Unknown")
            with self.db.connect() as conn:
                conn.execute(
                    "INSERT INTO matches (group_name, keyword, sender, message, message_id, matched_at)"
                    " VALUES (?,?,?,?,?,?)",
                    (group_name, ", ".join(found), sender_name, text, event.message.id, now()),
                )
            link = message_link(username, getattr(chat, "id", None) if event.is_channel else None,
                                event.message.id)
            keywords = ", ".join(f"`{k}`" for k in found)
            notification = (
                f"**Deal alert!**\n\n"
                f"Keyword(s): {keywords}\n"
                f"Group: `{group_name}`\n"
                f"From: {sender_name}\n\n"
                f"Message:\n{text[:800]}\n\n{link}"
            )
            try:
                await self.bot_client.send_message(self.settings.chat_id, notification,
                                                   parse_mode="markdown")
                log.info("Notification sent -- group: %s, keywords: %s", group_name, found)
            except Exception as e:
                log.error("Failed to send notification: %s", e)

    def _find_matches(self, username: str, title: str, text: str) -> list[tuple[str, list[str]]]:
        names = {n.lower() for n in (username, title) if n}
        result = []
        with self.db.connect() as conn:
            for group in conn.execute("SELECT * FROM groups WHERE active = 1").fetchall():
                if group["name"].lstrip("@").lower() not in names:
                    continue
                keywords = conn.execute(
                    "SELECT keyword FROM keywords WHERE group_id = ? AND active = 1", (group["id"],)
                ).fetchall()
                found = [k["keyword"] for k in keywords if matches(k["keyword"], text)]
                if found:
                    result.append((group["name"], found))
        return result

    async def _disconnect(self):
        self.running = False
        for client in (self.user_client, self.bot_client):
            if client:
                try:
                    await client.disconnect()
                except Exception:
                    log.exception("Failed to disconnect")

    async def stop(self):
        for task in self.tasks:
            task.cancel()
        await asyncio.gather(*self.tasks, return_exceptions=True)
        await self._disconnect()
