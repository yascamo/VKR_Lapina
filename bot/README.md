Simple Telegram alert bot

Usage

- Copy `bot/config.example.json` to `bot/config.json` and fill `bot_token` (Telegram bot token) and optionally `bot_secret` and `server_url`.
- Or set env variables: `BOT_TOKEN`, `SERVER_URL`, `BOT_SECRET`, `BOT_PORT`.
- Run:

```bash
python bot/bot.py
```

Commands (in Telegram chat with the bot):
- `/auth <API_KEY>` — verify API key with central server and subscribe this chat for alerts (server will receive chat_id and will start sending alerts)
- `/unsubscribe` — unsubscribe this chat
- `/status` — list subscriptions
- `/help` — show help

Incoming alerts

Configure the central server `MON_TELEGRAM_BOT_URL` to point to this bot's `/send` endpoint, e.g.: `http://<bot-host>:5000/send?secret=your-secret`
The server will POST JSON {"chat_id": ..., "text": ...} and the bot will forward to the Telegram chat.
