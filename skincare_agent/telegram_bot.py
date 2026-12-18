"""Long-polling Telegram adapter using only urllib."""

from __future__ import annotations

import json
import time
from urllib.error import URLError
from urllib.request import Request, urlopen

from . import config
from .agent import Session, SkincareAgent
from .journal import HashJournal
from .qwen import QwenPolisher


MAIN_KEYBOARD = {
    "keyboard": [
        [{"text": "🔎 Узнать тип кожи"}, {"text": "🧴 Подобрать уход"}],
        [{"text": "📋 Анализировать мой уход"}, {"text": "🔄 Заменить средство"}],
        [{"text": "🙋 Позвать модератора"}],
    ],
    "resize_keyboard": True,
    "is_persistent": True,
}


class TelegramAPI:
    def __init__(self, token: str):
        self.base = f"https://api.telegram.org/bot{token}/"

    def call(self, method: str, payload: dict):
        body = json.dumps(payload).encode("utf-8")
        request = Request(self.base + method, data=body, headers={"Content-Type": "application/json"})
        with urlopen(request, timeout=35) as response:
            result = json.loads(response.read().decode("utf-8"))
        if not result.get("ok"):
            raise RuntimeError("Telegram API rejected a request")
        return result["result"]


def run_bot() -> None:
    if not config.TELEGRAM_BOT_TOKEN:
        raise SystemExit("TELEGRAM_BOT_TOKEN is empty. Copy .env.example to .env and add the token from @BotFather.")
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    journal = HashJournal(config.DATA_DIR / "events.jsonl")
    if not journal.integrity_ok:
        raise SystemExit("Event journal integrity check failed. Run python verify_journal.py and inspect the broken record.")
    qwen = QwenPolisher(config.OLLAMA_ENABLED, config.OLLAMA_URL, config.OLLAMA_MODEL, config.OLLAMA_TIMEOUT_SECONDS)
    agent = SkincareAgent(journal, qwen)
    api = TelegramAPI(config.TELEGRAM_BOT_TOKEN)
    sessions: dict[int, Session] = {}
    handoffs: dict[str, int] = {}  # RAM only; never written to the event log.
    offset = None
    print("Bot started. Event log stores no message text or Telegram IDs.")
    while True:
        try:
            request = {"timeout": 20}
            if offset is not None:
                request["offset"] = offset
            updates = api.call("getUpdates", request)
            for update in updates:
                offset = update["update_id"] + 1
                message = update.get("message", {})
                chat = message.get("chat", {})
                sender = message.get("from", {})
                chat_id = chat.get("id")
                sender_id = str(sender.get("id", ""))
                text = message.get("text", "")
                if not chat_id:
                    continue
                if message.get("photo"):
                    api.call("sendMessage", {
                        "chat_id": chat_id,
                        "text": "Фото не анализирую. Напиши текстом названия средств и, если знаешь, свой тип кожи.",
                        "reply_markup": MAIN_KEYBOARD,
                    })
                    continue
                if not text:
                    continue
                if config.HANDOFF_CHAT_ID and sender_id == config.HANDOFF_CHAT_ID and text.startswith("/reply "):
                    parts = text.split(" ", 2)
                    if len(parts) == 3 and parts[1] in handoffs:
                        target_chat = handoffs.pop(parts[1])
                        api.call("sendMessage", {"chat_id": target_chat, "text": f"Ответ специалиста по обращению {parts[1]}:\n{parts[2]}", "reply_markup": MAIN_KEYBOARD})
                        api.call("sendMessage", {"chat_id": chat_id, "text": "Ответ отправлен.", "reply_markup": MAIN_KEYBOARD})
                    else:
                        api.call("sendMessage", {"chat_id": chat_id, "text": "Формат: /reply CASE-ID текст. ID действует до перезапуска бота.", "reply_markup": MAIN_KEYBOARD})
                    continue
                session = sessions.setdefault(chat_id, Session())
                session, result = agent.handle(text, session)
                sessions[chat_id] = session
                api.call("sendMessage", {"chat_id": chat_id, "text": result.text, "disable_web_page_preview": True, "reply_markup": MAIN_KEYBOARD})
                if result.handoff and config.HANDOFF_CHAT_ID:
                    handoffs[result.case_id] = chat_id
                    api.call("sendMessage", {
                        "chat_id": config.HANDOFF_CHAT_ID,
                        "text": f"Новое обращение {result.case_id}: категория {result.category}. Текст пользователя не переслан и в журнале не сохранялся. Ответить: /reply {result.case_id} ваш текст",
                    })
        except (URLError, TimeoutError, OSError, RuntimeError, ValueError, KeyError) as exc:
            # Do not print exception payloads: API errors can include user-supplied data.
            print(f"Telegram connection error ({type(exc).__name__}); retrying in 3 seconds.")
            time.sleep(3)

