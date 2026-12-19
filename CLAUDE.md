# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

Promoseek watches the Telegram channels its owner follows and sends a bot message when a post matches a keyword. Each person self-hosts one copy with their own Telegram account and bot. It is not a multi-user product.

## Commands

```
pip install -r requirements-dev.txt
python -m unittest                                   # all tests, no Telegram access needed
python -m unittest tests.test_matching               # one module
python -m unittest tests.test_app.ApiTest.test_password   # one test
uvicorn app:app --port 8888                          # run; needs .env (see .env.example)
python login.py                                      # first Telegram login, interactive
```

The page opens without Telegram credentials and shows what is missing, so UI and API work needs no account. There is no linter or build step. CI (`.github/workflows/tests.yml`) runs the tests and builds and starts the Docker image.

## Architecture

One process holds the FastAPI app and two Telethon clients that share the event loop. Bots cannot read third-party channels, so the owner's **user** client reads and the **bot** client only sends notifications.

Flow: `MonitorManager.handle_message` receives every new message of the account, filters by channel name in SQLite, calls `matching.matches`, stores the match, then notifies.

- `MonitorManager.start` returns immediately and connects in a background task, so the page can show `offline_reason()`. Temporary failures retry. Rejected credentials or a missing login stop and wait for a restart.
- After a successful start, the watchdog exits the process when Telegram stays offline for 5 minutes. It relies on systemd or Docker to restart it.
- Only one process may use a `.session` file at a time. That is why a missing login is not retried while `login.py` may be running.

## Constraints

- `matching.py` must stay free of Telegram and database imports. Keyword and text are split into runs of letters and digits and compared as a contiguous sequence. Line breaks and spaced dashes separate sequences, and `-word` excludes. Loosening these rules creates false alerts, the main complaint to avoid, so add real posts as test cases for any change.
- Channel messages are untrusted. Everything placed in `innerHTML` in `templates/index.html` must go through `esc` or `formatMessage`.
- Without `PROMOSEEK_PASSWORD`, the middleware in `app.py` accepts only `localhost` or IP addresses as Host, which blocks DNS rebinding. `/metrics` is always open and must expose only connection state.
- Existing installs upgrade in place: keep the session and database file names and the table layout compatible.
- `tests/test_app.py` sets environment variables before importing `app`, because settings load at import time.

## Conventions

Code, comments and UI text are in English. `README.md`, docs and commit messages are in Brazilian Portuguese. `README.en.md` is the English version of `README.md`: change both together. `privado/` is ignored by git and holds the maintainer's own notes: never copy its content into tracked files.
