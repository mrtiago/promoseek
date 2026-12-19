#!/usr/bin/env python3
"""Promoseek: web page and API."""

import base64
import ipaddress
import logging
import os
import secrets
import sqlite3
from contextlib import asynccontextmanager
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, PlainTextResponse, Response
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

from config import APP_DIR, load_settings
from db import Database, now
from monitor import MonitorManager

os.umask(0o077)  # new sessions and databases readable by the owner only

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)


class _SkipPolling(logging.Filter):
    """Keep successful page refreshes and Prometheus scrapes out of the access log."""

    def filter(self, record):
        message = record.getMessage()
        polling = '"GET /api/' in message or '"GET /metrics' in message
        return not (polling and message.endswith(" 200"))


logging.getLogger("uvicorn.access").addFilter(_SkipPolling())

settings = load_settings()
db = Database(settings.db_path)
monitor = MonitorManager(settings, db)


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init()
    if not settings.password:
        logging.warning("PROMOSEEK_PASSWORD is not set: anyone who reaches this port can use the page.")
    await monitor.start()
    yield
    await monitor.stop()


app = FastAPI(title="Promoseek", lifespan=lifespan)
templates = Jinja2Templates(directory=str(APP_DIR / "templates"))


def _authorized(header: str) -> bool:
    scheme, _, encoded = header.partition(" ")
    if scheme.lower() != "basic":
        return False
    try:
        _, _, password = base64.b64decode(encoded).partition(b":")
    except ValueError:
        return False
    return secrets.compare_digest(password, settings.password.encode())


def _local_host(header: str) -> bool:
    """True for localhost or a plain IP address, which a malicious domain cannot fake."""
    try:
        host = urlsplit(f"//{header}").hostname or ""
        return host == "localhost" or bool(ipaddress.ip_address(host))
    except ValueError:
        return False


@app.middleware("http")
async def protect(request: Request, call_next):
    # /metrics stays open for Prometheus and only says whether Telegram is connected.
    if request.scope["path"] != "/metrics":
        if not settings.password:
            # Without a password, a website could point its own domain at this
            # machine and read the API through the browser (DNS rebinding).
            if not _local_host(request.headers.get("host", "")):
                return Response("Set PROMOSEEK_PASSWORD to open this page through a domain name.", 403)
        elif not _authorized(request.headers.get("authorization", "")):
            return Response("Password required.", 401,
                            {"WWW-Authenticate": 'Basic realm="Promoseek", charset="UTF-8"'})
    return await call_next(request)


class GroupCreate(BaseModel):
    name: str


class KeywordCreate(BaseModel):
    keyword: str


class TogglePayload(BaseModel):
    active: bool


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    return templates.TemplateResponse(request, "index.html")


# GROUPS

@app.get("/api/groups")
def list_groups():
    with db.connect() as conn:
        groups = [dict(r) for r in conn.execute("SELECT * FROM groups ORDER BY added_at DESC")]
        for group in groups:
            group["keywords"] = [dict(k) for k in conn.execute(
                "SELECT * FROM keywords WHERE group_id = ? ORDER BY added_at DESC", (group["id"],))]
    return groups


@app.post("/api/groups")
def add_group(body: GroupCreate):
    name = body.name.strip().lstrip("@")
    if not name:
        raise HTTPException(400, "Group name is required.")
    try:
        with db.connect() as conn:
            conn.execute("INSERT INTO groups (name, active, added_at) VALUES (?, 1, ?)", (name, now()))
    except sqlite3.IntegrityError:
        raise HTTPException(409, f"Group '{name}' already exists.")
    return {"ok": True}


@app.patch("/api/groups/{group_id}")
def toggle_group(group_id: int, body: TogglePayload):
    with db.connect() as conn:
        conn.execute("UPDATE groups SET active = ? WHERE id = ?", (int(body.active), group_id))
    return {"ok": True}


@app.delete("/api/groups/{group_id}")
def delete_group(group_id: int):
    with db.connect() as conn:
        conn.execute("DELETE FROM groups WHERE id = ?", (group_id,))
    return {"ok": True}


# KEYWORDS

@app.post("/api/groups/{group_id}/keywords")
def add_keyword(group_id: int, body: KeywordCreate):
    keyword = " ".join(body.keyword.lower().split())
    if all(word.startswith("-") for word in keyword.split()):
        raise HTTPException(400, "Type at least one word to look for.")
    try:
        with db.connect() as conn:
            if not conn.execute("SELECT 1 FROM groups WHERE id = ?", (group_id,)).fetchone():
                raise HTTPException(404, "Group not found.")
            conn.execute(
                "INSERT INTO keywords (group_id, keyword, active, added_at) VALUES (?, ?, 1, ?)",
                (group_id, keyword, now()))
    except sqlite3.IntegrityError:
        raise HTTPException(409, f"Keyword '{keyword}' already exists in this group.")
    return {"ok": True}


@app.patch("/api/keywords/{keyword_id}")
def toggle_keyword(keyword_id: int, body: TogglePayload):
    with db.connect() as conn:
        conn.execute("UPDATE keywords SET active = ? WHERE id = ?", (int(body.active), keyword_id))
    return {"ok": True}


@app.delete("/api/keywords/{keyword_id}")
def delete_keyword(keyword_id: int):
    with db.connect() as conn:
        conn.execute("DELETE FROM keywords WHERE id = ?", (keyword_id,))
    return {"ok": True}


# MATCHES

@app.get("/api/matches")
def list_matches(limit: int = Query(50, ge=1, le=500)):
    with db.connect() as conn:
        return [dict(r) for r in conn.execute(
            "SELECT * FROM matches ORDER BY matched_at DESC, id DESC LIMIT ?", (limit,))]


@app.delete("/api/matches")
def clear_matches():
    with db.connect() as conn:
        conn.execute("DELETE FROM matches")
    return {"ok": True}


# STATUS

@app.get("/api/status")
def status():
    with db.connect() as conn:
        def count(query):
            return conn.execute(query).fetchone()[0]
        return {
            "running": monitor.connected(),
            "detail": monitor.detail,
            "active_groups": count("SELECT COUNT(*) FROM groups WHERE active=1"),
            "active_keywords": count("SELECT COUNT(*) FROM keywords WHERE active=1"),
            "total_matches": count("SELECT COUNT(*) FROM matches"),
        }


@app.get("/metrics", response_class=PlainTextResponse)
def metrics():
    def up(client):
        return int(bool(monitor.running and client and client.is_connected()))
    return (
        "# HELP promoseek_telegram_connected 1 if the Telegram client is connected.\n"
        "# TYPE promoseek_telegram_connected gauge\n"
        f'promoseek_telegram_connected{{client="user"}} {up(monitor.user_client)}\n'
        f'promoseek_telegram_connected{{client="bot"}} {up(monitor.bot_client)}\n'
    )


@app.get("/api/my-groups")
async def my_groups():
    if not monitor.connected():
        raise HTTPException(503, monitor.detail or "Telegram not connected.")
    return [
        {
            "title": dialog.title,
            "username": getattr(dialog.entity, "username", None),
            "type": "channel" if dialog.is_channel else "group",
            "id": dialog.id,
        }
        async for dialog in monitor.user_client.iter_dialogs()
        if dialog.is_group or dialog.is_channel
    ]
