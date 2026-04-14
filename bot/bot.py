#!/usr/bin/env python3
from __future__ import annotations

import asyncio
import json
import logging
import os
from pathlib import Path
from typing import Any

import httpx
from aiohttp import web

LOG = logging.getLogger("alert-bot")

BASE_DIR = Path(__file__).resolve().parent
DATA_FILE = BASE_DIR / "data.json"


def load_config() -> dict[str, Any]:
    # Load from env or config.json
    cfg_path = BASE_DIR / "config.json"
    cfg = {}
    if cfg_path.exists():
        cfg = json.loads(cfg_path.read_text())
    # override with env
    cfg["bot_token"] = os.environ.get("BOT_TOKEN") or cfg.get("bot_token")
    cfg["server_url"] = os.environ.get("SERVER_URL") or cfg.get("server_url") or "http://localhost:8000"
    cfg["bot_secret"] = os.environ.get("BOT_SECRET") or cfg.get("bot_secret")
    cfg["poll_interval"] = float(os.environ.get("POLL_INTERVAL") or cfg.get("poll_interval") or 1.0)
    return cfg


class Bot:
    def __init__(self, token: str, server_url: str, secret: str | None = None, poll_interval: float = 1.0):
        self.token = token
        self.server_url = server_url.rstrip("/")
        self.secret = secret
        self.poll_interval = poll_interval
        # Use a longer read timeout to support Telegram long polling
        timeout = httpx.Timeout(10.0, read=60.0)
        self.http = httpx.AsyncClient(timeout=timeout)
        self.offset = 0
        self._data: dict[str, str] = {}  # chat_id -> api_key
        self._load_data()

    def _load_data(self) -> None:
        if DATA_FILE.exists():
            try:
                self._data = json.loads(DATA_FILE.read_text())
            except Exception:
                LOG.exception("failed to load data file")
                self._data = {}

    def _save_data(self) -> None:
        try:
            DATA_FILE.write_text(json.dumps(self._data))
        except Exception:
            LOG.exception("failed to save data file")

    async def send_message(self, chat_id: str | int, text: str) -> None:
        url = f"https://api.telegram.org/bot{self.token}/sendMessage"
        payload = {"chat_id": int(chat_id), "text": text}
        try:
            r = await self.http.post(url, json=payload)
            # log response for debugging
            LOG.info("telegram send response %s %s", r.status_code, r.text[:300])
            r.raise_for_status()
        except Exception:
            LOG.exception("failed to send message to %s", chat_id)

    async def handle_update(self, upd: dict[str, Any]) -> None:
        msg = upd.get("message") or upd.get("edited_message")
        if not msg:
            return
        chat = msg.get("chat", {})
        chat_id = str(chat.get("id"))
        text = msg.get("text", "").strip()
        if not text:
            return

        LOG.info("received from %s: %s", chat_id, text)
        if text.startswith("/auth"):
            parts = text.split()
            if len(parts) < 2:
                await self.send_message(chat_id, "Usage: /auth <API_KEY>")
                return
            api_key = parts[1].strip()
            # verify by calling server thresholds endpoint
            try:
                r = await self.http.get(f"{self.server_url}/api/thresholds", headers={"X-API-Key": api_key})
                if r.status_code == 200:
                    # subscribe chat
                    sub = await self.http.post(f"{self.server_url}/api/alerts/subscribe", headers={"X-API-Key": api_key, "Content-Type": "application/json"}, json={"chat_id": chat_id})
                    if sub.status_code in (200,201):
                        self._data[chat_id] = api_key
                        self._save_data()
                        await self.send_message(chat_id, "Аутентификация успешна и подписка создана.")
                    else:
                        await self.send_message(chat_id, f"Аутентификация успешна, но не удалось подписаться: {sub.status_code}")
                else:
                    await self.send_message(chat_id, "Неверный API Key")
            except Exception:
                LOG.exception("auth check failed")
                await self.send_message(chat_id, "Ошибка при проверке API Key")

        elif text.startswith("/unsubscribe"):
            api_key = self._data.get(chat_id)
            if not api_key:
                await self.send_message(chat_id, "Вы не авторизованы. Используйте /auth <API_KEY>")
                return
            try:
                r = await self.http.post(f"{self.server_url}/api/alerts/unsubscribe", headers={"X-API-Key": api_key, "Content-Type": "application/json"}, json={"chat_id": chat_id})
                if r.status_code == 200:
                    self._data.pop(chat_id, None)
                    self._save_data()
                    await self.send_message(chat_id, "Отписка выполнена.")
                else:
                    await self.send_message(chat_id, f"Не удалось отписаться: {r.status_code}")
            except Exception:
                LOG.exception("unsubscribe failed")
                await self.send_message(chat_id, "Ошибка при отписке")

        elif text.startswith("/status"):
            api_key = self._data.get(chat_id)
            if not api_key:
                await self.send_message(chat_id, "Вы не авторизованы. Используйте /auth <API_KEY>")
                return
            try:
                r = await self.http.get(f"{self.server_url}/api/alerts/subscriptions", headers={"X-API-Key": api_key})
                if r.status_code == 200:
                    subs = r.json()
                    await self.send_message(chat_id, f"Ваши подписки: {json.dumps(subs, ensure_ascii=False)}")
                else:
                    await self.send_message(chat_id, f"Не удалось получить подписки: {r.status_code}")
            except Exception:
                LOG.exception("status failed")
                await self.send_message(chat_id, "Ошибка при получении статуса")

        elif text.startswith("/help"):
            await self.send_message(chat_id, "/auth <API_KEY> — связать ваш чат с аккаунтом\n/unsubscribe — отписаться\n/status — показать подписки\n/help — помощь")

    async def poll_updates(self):
        url = f"https://api.telegram.org/bot{self.token}/getUpdates"
        # Use a larger Telegram timeout (server-side long-poll duration)
        tg_timeout = 30
        while True:
            try:
                params = {"timeout": tg_timeout, "offset": self.offset + 1}
                r = await self.http.get(url, params=params)
                r.raise_for_status()
                j = r.json()
                for upd in j.get("result", []):
                    self.offset = max(self.offset, upd.get("update_id", 0))
                    await self.handle_update(upd)
            except httpx.ReadTimeout:
                # Read timed out, which is expected for long polling when no updates arrive.
                LOG.debug("long poll read timeout (no updates)")
            except Exception:
                LOG.exception("poll error")
            await asyncio.sleep(self.poll_interval)

    async def send_endpoint(self, request: web.Request) -> web.Response:
        # Accept POST from server: JSON {"chat_id":..., "text":...}
        # Optionally validate query param secret
        q = request.rel_url.query.get("secret")
        if self.secret and q != self.secret:
            return web.json_response({"error": "invalid secret"}, status=401)
        try:
            data = await request.json()
            LOG.info("/send received: %s", data)
            chat_id = data.get("chat_id")
            text = data.get("text")
            if not chat_id or not text:
                return web.json_response({"error": "missing fields"}, status=400)
            await self.send_message(chat_id, text)
            return web.json_response({"status": "ok"})
        except Exception:
            LOG.exception("send endpoint error")
            return web.json_response({"error": "internal"}, status=500)

    async def run(self, host: str = "0.0.0.0", port: int = 5000):
        app = web.Application()
        app.router.add_post("/send", self.send_endpoint)

        runner = web.AppRunner(app)
        await runner.setup()
        site = web.TCPSite(runner, host, port)
        await site.start()
        LOG.info("bot http server started on %s:%s", host, port)

        # start polling
        await self.poll_updates()


async def main():
    logging.basicConfig(level=logging.INFO)
    cfg = load_config()
    token = cfg.get("bot_token")
    if not token:
        print("BOT_TOKEN not configured (env BOT_TOKEN or bot/config.json)")
        return
    bot = Bot(token=token, server_url=cfg.get("server_url"), secret=cfg.get("bot_secret"), poll_interval=cfg.get("poll_interval", 1.0))
    await bot.run(host="0.0.0.0", port=int(os.environ.get("BOT_PORT", 5000)))


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
