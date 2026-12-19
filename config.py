"""Settings, read from environment variables or from a .env file next to the code."""

import os
import time
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

APP_DIR = Path(__file__).resolve().parent


@dataclass(frozen=True)
class Settings:
    api_id: int
    api_hash: str
    bot_token: str
    chat_id: int
    data_dir: Path
    password: str

    @property
    def db_path(self) -> Path:
        return self.data_dir / "monitor.db"

    @property
    def user_session(self) -> str:
        return str(self.data_dir / "monitor_session")

    @property
    def bot_session(self) -> str:
        return str(self.data_dir / "bot_session")

    def missing(self) -> list[str]:
        values = {
            "TG_API_ID": self.api_id,
            "TG_API_HASH": self.api_hash,
            "TG_BOT_TOKEN": self.bot_token,
            "TG_CHAT_ID": self.chat_id,
        }
        return [name for name, value in values.items() if not value]


def _integer(name: str) -> int:
    raw = os.environ.get(name, "").strip()
    try:
        return int(raw or 0)
    except ValueError:
        raise SystemExit(f"{name} must be a number. Check your .env file.") from None


def load_settings() -> Settings:
    load_dotenv(APP_DIR / ".env")
    if hasattr(time, "tzset"):  # apply TZ from .env; not available on Windows
        time.tzset()
    return Settings(
        api_id=_integer("TG_API_ID"),
        api_hash=os.environ.get("TG_API_HASH", "").strip(),
        bot_token=os.environ.get("TG_BOT_TOKEN", "").strip(),
        chat_id=_integer("TG_CHAT_ID"),
        data_dir=Path(os.environ.get("PROMOSEEK_DATA_DIR", "").strip() or APP_DIR),
        password=os.environ.get("PROMOSEEK_PASSWORD", ""),
    )
