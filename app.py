#!/usr/bin/env python3

import asyncio
import logging
import sqlite3
import os
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Optional

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
from telethon import TelegramClient, events

from matching import matches

# CONFIGURATION
API_ID     = int(os.environ.get("TG_API_ID", "0"))
API_HASH   = os.environ.get("TG_API_HASH", "")
BOT_TOKEN  = os.environ.get("TG_BOT_TOKEN", "")
MY_CHAT_ID = int(os.environ.get("TG_CHAT_ID", "0"))
DB_PATH     = "/opt/telegram-monitor/monitor.db"
SESSION_DIR = "/opt/telegram-monitor"

# If either client stays disconnected this long, exit so systemd restarts us.
WATCHDOG_INTERVAL   = 30   # seconds between checks
WATCHDOG_MAX_OFFLINE = 300 # seconds offline before forcing a restart

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger(__name__)

# DATABASE

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS groups (
            id       INTEGER PRIMARY KEY AUTOINCREMENT,
            name     TEXT NOT NULL UNIQUE,
            active   INTEGER NOT NULL DEFAULT 1,
            added_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS keywords (
            id       INTEGER PRIMARY KEY AUTOINCREMENT,
            group_id INTEGER NOT NULL REFERENCES groups(id) ON DELETE CASCADE,
            keyword  TEXT NOT NULL,
            active   INTEGER NOT NULL DEFAULT 1,
            added_at TEXT NOT NULL,
            UNIQUE(group_id, keyword)
        );
        CREATE TABLE IF NOT EXISTS matches (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            group_name TEXT NOT NULL,
            keyword    TEXT NOT NULL,
            sender     TEXT,
            message    TEXT NOT NULL,
            message_id INTEGER,
            matched_at TEXT NOT NULL
        );
    """)
    conn.commit()
    conn.close()

# TELETHON MANAGER

class MonitorManager:
    def __init__(self):
        self.user_client: Optional[TelegramClient] = None
        self.bot_client: Optional[TelegramClient] = None
        self.running = False
        self.watchdog_task: Optional[asyncio.Task] = None

    def connected(self) -> bool:
        return bool(
            self.running
            and self.user_client and self.user_client.is_connected()
            and self.bot_client and self.bot_client.is_connected()
        )

    async def watchdog(self):
        offline_since = None
        while True:
            await asyncio.sleep(WATCHDOG_INTERVAL)
            if self.connected():
                if offline_since is not None:
                    log.info("Watchdog: Telegram connection restored.")
                offline_since = None
                continue
            now = asyncio.get_running_loop().time()
            if offline_since is None:
                offline_since = now
                log.warning("Watchdog: Telegram client disconnected, waiting for reconnect...")
            elif now - offline_since >= WATCHDOG_MAX_OFFLINE:
                log.error("Watchdog: offline for %ds, exiting so systemd restarts the service.",
                          int(now - offline_since))
                logging.shutdown()
                os._exit(1)

    async def start(self):
        if not all([API_ID, API_HASH, BOT_TOKEN, MY_CHAT_ID]):
            log.warning("Telegram credentials not fully configured.")
            return

        self.user_client = TelegramClient(f"{SESSION_DIR}/monitor_session", API_ID, API_HASH, connection_retries=-1, retry_delay=5, auto_reconnect=True)
        self.bot_client  = TelegramClient(f"{SESSION_DIR}/bot_session", API_ID, API_HASH, connection_retries=-1, retry_delay=5, auto_reconnect=True)

        await self.bot_client.start(bot_token=BOT_TOKEN)
        await self.user_client.start()

        @self.user_client.on(events.NewMessage())
        async def handler(event):
            await self.handle_message(event)

        self.running = True
        self.watchdog_task = asyncio.create_task(self.watchdog())
        log.info("Telethon monitor started.")

    async def handle_message(self, event):
        text = event.message.text or ""
        if not text:
            return

        chat = await event.get_chat()
        chat_username = getattr(chat, "username", None) or ""
        chat_title    = getattr(chat, "title", None) or chat_username

        conn = get_db()
        groups = conn.execute("SELECT * FROM groups WHERE active = 1").fetchall()

        for group in groups:
            group_name = group["name"].lstrip("@").lower()
            if group_name not in [chat_username.lower(), chat_title.lower()]:
                continue

            keywords = conn.execute(
                "SELECT * FROM keywords WHERE group_id = ? AND active = 1",
                (group["id"],)
            ).fetchall()

            matched = [kw["keyword"] for kw in keywords if matches(kw["keyword"], text)]
            if not matched:
                continue

            sender     = getattr(event.sender, "first_name", None) or "Unknown"
            username   = getattr(event.sender, "username", None)
            sender_str = f"@{username}" if username else sender
            keyword_str = ", ".join(f"`{k}`" for k in matched)

            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            conn.execute(
                "INSERT INTO matches (group_name, keyword, sender, message, message_id, matched_at) VALUES (?,?,?,?,?,?)",
                (group["name"], ", ".join(matched), sender_str, text, event.message.id, now)
            )
            conn.commit()

            notification = (
                f"*Deal alert!*\n\n"
                f"Keyword(s): {keyword_str}\n"
                f"Group: `{group['name']}`\n"
                f"From: {sender_str}\n\n"
                f"Message:\n{text[:800]}\n\n"
                f"https://t.me/{chat_username}/{event.message.id}"
            )

            try:
                await self.bot_client.send_message(MY_CHAT_ID, notification, parse_mode="markdown")
                log.info("Notification sent -- group: %s, keywords: %s", group["name"], matched)
            except Exception as e:
                log.error("Failed to send notification: %s", e)

        conn.close()

    async def stop(self):
        if self.watchdog_task:
            self.watchdog_task.cancel()
        if self.user_client:
            await self.user_client.disconnect()
        if self.bot_client:
            await self.bot_client.disconnect()
        self.running = False

monitor = MonitorManager()

# LIFESPAN

@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    await monitor.start()
    yield
    await monitor.stop()

app = FastAPI(lifespan=lifespan)
templates = Jinja2Templates(directory=f"{os.path.dirname(os.path.abspath(__file__))}/templates")

# MODELS

class GroupCreate(BaseModel):
    name: str

class KeywordCreate(BaseModel):
    keyword: str

class TogglePayload(BaseModel):
    active: bool

# ROUTES - UI

@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    return templates.TemplateResponse(request, "index.html")

# ROUTES - GROUPS

@app.get("/api/groups")
def list_groups():
    conn = get_db()
    rows = conn.execute("SELECT * FROM groups ORDER BY added_at DESC").fetchall()
    result = []
    for r in rows:
        keywords = conn.execute(
            "SELECT * FROM keywords WHERE group_id = ? ORDER BY added_at DESC", (r["id"],)
        ).fetchall()
        result.append({**dict(r), "keywords": [dict(k) for k in keywords]})
    conn.close()
    return result

@app.post("/api/groups")
def add_group(body: GroupCreate):
    name = body.name.strip().lstrip("@")
    if not name:
        raise HTTPException(400, "Group name is required.")
    conn = get_db()
    try:
        conn.execute(
            "INSERT INTO groups (name, active, added_at) VALUES (?, 1, ?)",
            (name, datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
        )
        conn.commit()
    except sqlite3.IntegrityError:
        raise HTTPException(409, f"Group '{name}' already exists.")
    finally:
        conn.close()
    return {"ok": True}

@app.patch("/api/groups/{group_id}")
def toggle_group(group_id: int, body: TogglePayload):
    conn = get_db()
    conn.execute("UPDATE groups SET active = ? WHERE id = ?", (int(body.active), group_id))
    conn.commit()
    conn.close()
    return {"ok": True}

@app.delete("/api/groups/{group_id}")
def delete_group(group_id: int):
    conn = get_db()
    conn.execute("DELETE FROM groups WHERE id = ?", (group_id,))
    conn.commit()
    conn.close()
    return {"ok": True}

# ROUTES - KEYWORDS

@app.post("/api/groups/{group_id}/keywords")
def add_keyword(group_id: int, body: KeywordCreate):
    keyword = body.keyword.strip().lower()
    if not keyword:
        raise HTTPException(400, "Keyword is required.")
    conn = get_db()
    try:
        conn.execute(
            "INSERT INTO keywords (group_id, keyword, active, added_at) VALUES (?, ?, 1, ?)",
            (group_id, keyword, datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
        )
        conn.commit()
    except sqlite3.IntegrityError:
        raise HTTPException(409, f"Keyword '{keyword}' already exists in this group.")
    finally:
        conn.close()
    return {"ok": True}

@app.patch("/api/keywords/{keyword_id}")
def toggle_keyword(keyword_id: int, body: TogglePayload):
    conn = get_db()
    conn.execute("UPDATE keywords SET active = ? WHERE id = ?", (int(body.active), keyword_id))
    conn.commit()
    conn.close()
    return {"ok": True}

@app.delete("/api/keywords/{keyword_id}")
def delete_keyword(keyword_id: int):
    conn = get_db()
    conn.execute("DELETE FROM keywords WHERE id = ?", (keyword_id,))
    conn.commit()
    conn.close()
    return {"ok": True}

# ROUTES - MATCHES

@app.get("/api/matches")
def list_matches(limit: int = 50):
    conn = get_db()
    rows = conn.execute(
        "SELECT * FROM matches ORDER BY matched_at DESC LIMIT ?", (limit,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]

@app.delete("/api/matches")
def clear_matches():
    conn = get_db()
    conn.execute("DELETE FROM matches")
    conn.commit()
    conn.close()
    return {"ok": True}

# ROUTES - STATUS

@app.get("/api/status")
def status():
    conn = get_db()
    total_groups   = conn.execute("SELECT COUNT(*) FROM groups WHERE active=1").fetchone()[0]
    total_keywords = conn.execute("SELECT COUNT(*) FROM keywords WHERE active=1").fetchone()[0]
    total_matches  = conn.execute("SELECT COUNT(*) FROM matches").fetchone()[0]
    conn.close()
    return {
        "running": monitor.connected(),
        "active_groups": total_groups,
        "active_keywords": total_keywords,
        "total_matches": total_matches,
    }

# ROUTES - METRICS (Prometheus)

@app.get("/metrics", response_class=PlainTextResponse)
def metrics():
    def up(c):
        return 1 if (monitor.running and c and c.is_connected()) else 0
    lines = [
        "# HELP promoseek_telegram_connected 1 if the Telegram client is connected.",
        "# TYPE promoseek_telegram_connected gauge",
        f'promoseek_telegram_connected{{client="user"}} {up(monitor.user_client)}',
        f'promoseek_telegram_connected{{client="bot"}} {up(monitor.bot_client)}',
    ]
    return "\n".join(lines) + "\n"

# ROUTES - MY GROUPS

@app.get("/api/my-groups")
async def my_groups():
    if not monitor.connected():
        raise HTTPException(503, "Telethon not connected.")
    result = []
    async for dialog in monitor.user_client.iter_dialogs():
        if dialog.is_group or dialog.is_channel:
            result.append({
                "title": dialog.title,
                "username": getattr(dialog.entity, "username", None),
                "type": "channel" if dialog.is_channel else "group",
                "id": dialog.id,
            })
    return result

