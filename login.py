#!/usr/bin/env python3
"""First-time setup: logs in to Telegram and sends a test notification.

Telegram asks for your phone number, the code it sends you and, if you use it,
your two-step verification password. They go straight to Telegram and are not stored.
"""

import asyncio
import os

from telethon import errors

from config import load_settings
from monitor import build_client


RETRIES = 5  # fail with an error instead of trying forever


def ask_phone() -> str:
    return input("Phone number, with country code (+55...): ")


async def main():
    os.umask(0o077)
    settings = load_settings()
    missing = settings.missing()
    if missing:
        raise SystemExit("Fill these in your .env file first: " + ", ".join(missing))
    settings.data_dir.mkdir(parents=True, exist_ok=True)

    print("Step 1 of 2: your account, used to read the channels.")
    user = build_client(settings.user_session, settings, RETRIES)
    try:
        await user.start(phone=ask_phone)
    except errors.AuthKeyError:
        print("Telegram invalidated the saved session. Logging in again.")
        await user.disconnect()
        user.session.delete()
        user = build_client(settings.user_session, settings, RETRIES)
        await user.start(phone=ask_phone)
    me = await user.get_me()
    await user.disconnect()
    print(f"Logged in as {me.first_name}.")

    print("Step 2 of 2: your bot, used to notify you.")
    bot = build_client(settings.bot_session, settings, RETRIES)
    await bot.start(bot_token=settings.bot_token)
    try:
        await bot.send_message(settings.chat_id, "Promoseek is ready.")
        print("Test notification sent. Now start Promoseek.")
    except ValueError:
        name = (await bot.get_me()).username
        raise SystemExit(f"The bot cannot write to you yet. Open https://t.me/{name}, press Start, "
                         "check TG_CHAT_ID and run this again.") from None
    finally:
        await bot.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
