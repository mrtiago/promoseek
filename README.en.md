# Promoseek

[Português](README.md) | **English**

Personal deal monitor for Telegram. It reads the channels your account follows, looks for keywords in every new message and alerts you in a private chat through a bot. You set up channels and keywords on a web page.

Each person runs their own copy, with their own account and bot.

## Before you install

You need four values from Telegram, which go in the `.env` file. Take a few minutes and write each one down.

### 1. Create your bot

It is the one that sends you the alerts.

1. In Telegram, open [@BotFather](https://t.me/BotFather), the official bot for creating bots, and press **Start**.
2. Send `/newbot` and answer the questions. The chat looks similar to this:

```
You:        /newbot
BotFather:  Alright, a new bot. How are we going to call it?
You:        My deals
BotFather:  Now let's choose a username. It must end in `bot`.
You:        anas_deals_bot
BotFather:  Done! You will find it at t.me/anas_deals_bot
            Use this token to access the HTTP API:
            123456789:AAExampleToken
```

- The **name** can be anything, and you can change it later.
- The **username** must be unique on Telegram, have 5 to 32 Latin letters, numbers or `_`, and end in `bot`. If it is taken, BotFather asks for another one.
- The last line is the **token**. Copy all of it, including the numbers and the colon: it is your `TG_BOT_TOKEN`.

3. Open the `t.me/...` link it sent and press **Start**. Until you do, the bot cannot write to you.

The token controls the bot, so treat it like a password. If it leaks, send `/token` to BotFather to generate a new one.

### 2. Find your id

Open [@userinfobot](https://t.me/userinfobot), a third-party bot, and press **Start**. It replies with your `Id`, numbers only: it is your `TG_CHAT_ID`. Do not use your `@username` or the bot's id.

### 3. Get the API ID and API hash

They let Promoseek read the channels with your account.

1. Go to https://my.telegram.org and enter your phone number with the country code, such as `+15551234567`. The code arrives **inside Telegram**, not by SMS.
2. Open **API development tools**.
3. Fill in **App title** and **Short name** with any name, such as `promoseek`, and create it. You can leave the rest as it is.
4. Copy **App api_id** (`TG_API_ID`) and **App api_hash** (`TG_API_HASH`). The hash is secret and Telegram does not let you replace it.

### What the `.env` looks like

You create this file during the installation below. Filled in, it starts like this:

```
TG_API_ID=1234567
TG_API_HASH=0123abcd...
TG_BOT_TOKEN=123456789:AAExampleToken
TG_CHAT_ID=987654321
```

`login.py` checks everything: at the end, your bot sends you "Promoseek is ready.".

## Install with Docker

```
git clone https://github.com/mrtiago/promoseek.git
cd promoseek
cp .env.example .env
chmod 600 .env
```

Fill in `.env`, log in (Telegram asks for your phone number and a code) and start it:

```
docker compose run --rm promoseek python login.py
docker compose up -d
```

Open http://localhost:8888.

## Install without Docker

Requires Python 3.11 or newer.

```
python -m venv venv
venv/bin/pip install -r requirements.txt
cp .env.example .env
chmod 600 .env
```

Fill in `.env`, then:

```
venv/bin/python login.py
venv/bin/uvicorn app:app --port 8888
```

On Windows, skip `chmod` and replace `venv/bin/` with `venv\Scripts\`.

To run it as a Linux service, create a `promoseek` user, install in `/opt/promoseek` owned by that user and copy `deploy/promoseek.service` to `/etc/systemd/system/`.

## Use

1. Type the name of a channel you already follow and pick it from the list.
2. Add keywords to it.

If the page does not show "Online", it explains why at the top. If it asks for a new login, stop Promoseek before running `login.py`.

### How the search works

Case, accents, spacing and punctuation are ignored, but the order of the terms matters.

| Keyword | Finds | Does not find |
|---|---|---|
| `5060ti 16` | "RTX 5060 Ti 16GB", "5060TI, 16 GB" | "5060 Ti 8GB", "5060 Ti Infinity 16GB" |
| `5060ti 16 -radeon` | the same, except posts that mention Radeon | |
| `vader 5` | "Vader 5 Pro" | "Darth Vader - 5 year warranty" |

## Security

- By default the page only opens on the same computer. Set `PROMOSEEK_PASSWORD` before opening it to your local network. Without a password, it only answers to an IP address or `localhost`, not to a domain name. Do not expose it to the internet without HTTPS.
- The `*.session` files give access to your Telegram account. Treat them like a password, and the `.env` too.
- Do not use the same session on two machines at once: Telegram may invalidate it.
- Promoseek uses your personal account through the Telegram API. Read the [API terms](https://core.telegram.org/api/terms).

## Develop

```
pip install -r requirements-dev.txt
python -m unittest -v
```

The tests do not access Telegram. See [docs/arquitetura.md](docs/arquitetura.md) (in Portuguese).

## License

[MIT](LICENSE)
