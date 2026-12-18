"""Обмен с Telegram Bot API через длительный опрос сервера (long polling)."""

from __future__ import annotations

import json
import re
import secrets
import time
from http.client import HTTPException
from urllib.error import HTTPError, URLError
from urllib.request import Request, build_opener

from . import config, knowledge
from .agent import Session, SkincareAgent
from .journal import HashJournal
from .qwen import QwenPolisher
from .groq import GroqClient, NoRedirect


MAIN_KEYBOARD = {
    "keyboard": [
        [{"text": "🧴 Подобрать уход"}, {"text": "🔎 Определить тип кожи"}],
        [{"text": knowledge.ANALYZE}],
        [{"text": "🙋 Позвать модератора"}, {"text": "🏠 Меню"}],
    ],
    "input_field_placeholder": "Задай вопрос об уходе…",
    "resize_keyboard": True,
    "is_persistent": True,
}

BOT_SHORT_DESCRIPTION = "🌸 Корейский уход за кожей. Разбор средств по списку и фото, подбор ухода на утро и вечер."
BOT_DESCRIPTION = (
    "🌸 Seoul Glow Care\n\n"
    "Что нанести утром, а что оставить на вечер? Помогу разобраться в твоих средствах "
    "и собрать уход по типу кожи.\n\n"
    "Нажми «Запустить». В /analyze можно прислать список или фото упаковок без лица.\n\n"
    "Советы касаются только косметики. Я не ставлю диагнозы и не назначаю лечение."
)
BOT_COMMANDS = [
    {"command": name, "description": label}
    for name, label in (
        ("menu", "🌸 Главное меню"),
        ("analyze", "📋 Разобрать список или фото средств"),
        ("skin", "🔎 Определить тип кожи за 4 вопроса"),
        ("routine", "🧴 Подобрать уход на утро и вечер"),
        ("replace", "🔄 Найти замену средству"),
        ("moderator", "🙋 Позвать модератора"),
        ("report", "📊 Посмотреть статистику и проверку журнала"),
    )
]


QUESTION_KEYBOARDS = {
    0: {"inline_keyboard": [
        [
            {"text": "💧 Сухая / стянутая", "callback_data": "q1_dry"},
            {"text": "🙂 Сбалансированная", "callback_data": "q1_balanced"},
        ],
        [{"text": "🌿 Быстро жирнится", "callback_data": "q1_oily"}],
        [{"text": "✍️ Другое — напишу текстом", "callback_data": "q_other"}],
    ]},
    1: {"inline_keyboard": [
        [
            {"text": "✨ Всё лицо", "callback_data": "q2_all"},
            {"text": "Только Т-зона", "callback_data": "q2_tzone"},
        ],
        [{"text": "Почти нигде", "callback_data": "q2_none"}],
        [{"text": "✍️ Другое — напишу текстом", "callback_data": "q_other"}],
    ]},
    2: {"inline_keyboard": [
        [
            {"text": "💧 Сухие", "callback_data": "q3_dry"},
            {"text": "🙂 Обычные", "callback_data": "q3_normal"},
        ],
        [{"text": "🌿 Тоже блестят", "callback_data": "q3_oily"}],
        [{"text": "✍️ Другое — напишу текстом", "callback_data": "q_other"}],
    ]},
    3: {"inline_keyboard": [
        [
            {"text": "🌿 Простой уход", "callback_data": "q4_simple"},
            {"text": "💧 Сухость", "callback_data": "q4_dry"},
        ],
        [{"text": "✨ Беспокоит блеск", "callback_data": "q4_oily"}],
        [{"text": "✍️ Другое — напишу текстом", "callback_data": "q_other"}],
    ]},
}

SKIN_TYPE_MENU = {
    "inline_keyboard": [
        [
            {"text": "💧 Сухая кожа", "callback_data": "skin_dry"},
            {"text": "🌿 Жирная кожа", "callback_data": "skin_oily"},
        ],
        [
            {"text": "✨ Комбинированная кожа", "callback_data": "skin_combined"},
            {"text": "🌸 Нормальная кожа", "callback_data": "skin_normal"},
        ],
        [
            {"text": "🔎 Определить тип кожи", "callback_data": "skin_quiz"},
        ],
    ]
}

ROUTINE_ACTIONS = {
    "inline_keyboard": [[
        {"text": "🔄 Заменить средство", "callback_data": "replace"},
        {"text": "✨ Добавить под задачу", "callback_data": "concern"},
    ], [{"text": knowledge.ANALYZE, "callback_data": "analyze"}]]
}

CALLBACK_TEXT = {
    "skin_dry": "💧 Сухая кожа",
    "skin_oily": "🌿 Жирная кожа",
    "skin_combined": "✨ Комбинированная кожа",
    "skin_quiz": "🔎 Определить тип кожи",
    "skin_normal": "🌸 Нормальная кожа",
    "q1_dry": "Сухая и стянутая",
    "q1_balanced": "Сбалансированная",
    "q1_oily": "Быстро становится жирной",
    "q2_all": "Блеск по всему лицу",
    "q2_tzone": "Только в Т-зоне",
    "q2_none": "Почти нигде нет блеска",
    "q3_dry": "Щёки сухие",
    "q3_normal": "Щёки обычные",
    "q3_oily": "Щёки тоже блестят",
    "q4_simple": "Простой уход",
    "q4_dry": "Чувство сухости",
    "q4_oily": "Излишний блеск",
    "replace": "🔄 Заменить средство",
    "concern": "✨ Добавить под задачу",
    "menu": "/menu",
    "analyze": "/analyze",
}


for keyboard in [*QUESTION_KEYBOARDS.values(), SKIN_TYPE_MENU, ROUTINE_ACTIONS]:
    keyboard["inline_keyboard"].append([{"text": "🏠 Меню", "callback_data": "menu"}])


def menu_for_session(session: Session, result=None) -> dict | None:
    if session.flow == "routine_type":
        return SKIN_TYPE_MENU
    if result is not None and result.action == "routine_ready":
        return ROUTINE_ACTIONS
    if session.stage is not None:
        if session.awaiting_text:
            return None
        return QUESTION_KEYBOARDS.get(session.stage)
    return MAIN_KEYBOARD


MAX_PHOTO_BYTES = 3_000_000


class TelegramHTTPError(RuntimeError):
    """Только метод, код HTTP и известная причина конфликта без приватных данных."""

    retry_after = 0


def telegram_http_error(method: str, error: HTTPError) -> TelegramHTTPError:
    label = ""
    if error.code == 401:
        label = " (check bot token)"
    if method == "getUpdates" and error.code == 409:
        try:
            description = json.loads(error.read(4096)).get("description", "")
            if isinstance(description, str):
                if "webhook is active" in description.lower():
                    label = " (active webhook)"
                elif "other getupdates request" in description.lower():
                    label = " (another polling process)"
        except (AttributeError, HTTPException, OSError, ValueError):
            pass
    failure = TelegramHTTPError(f"Telegram {method} returned HTTP {error.code}{label}")
    if error.code == 429:
        try:
            seconds = json.loads(error.read(4096))["parameters"]["retry_after"]
            if type(seconds) is int and seconds > 0:
                failure.retry_after = seconds
        except (LookupError, TypeError, HTTPException, OSError, ValueError):
            pass
    return failure


class TelegramAPI:
    def __init__(self, token: str):
        self._http = build_opener(NoRedirect())
        self._files = f"https://api.telegram.org/file/bot{token}/"
        self.base = f"https://api.telegram.org/bot{token}/"

    def call(self, method: str, payload: dict):
        body = json.dumps(payload).encode("utf-8")
        return self._post(method, body, "application/json")

    def upload_jpeg(self, method: str, payload: dict, image: bytes):
        # Вложение передаётся напрямую в Telegram без публичного URL и без стороннего хранилища.
        boundary = secrets.token_hex(18)
        parts = []
        for name, value in payload.items():
            field = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
            parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{field}\r\n'.encode())
        parts.append((f'--{boundary}\r\nContent-Disposition: form-data; name="image"; '
                      'filename="seoul.jpg"\r\nContent-Type: image/jpeg\r\n\r\n').encode())
        parts.extend([image, f"\r\n--{boundary}--\r\n".encode()])
        return self._post(method, b"".join(parts), f"multipart/form-data; boundary={boundary}")

    def _post(self, method: str, body: bytes, content_type: str):
        request = Request(self.base + method, data=body, headers={"Content-Type": content_type})
        try:
            with self._http.open(request, timeout=35) as response:
                result = json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            with exc:
                raise telegram_http_error(method, exc) from None
        if not isinstance(result, dict) or not result.get("ok"):
            raise RuntimeError("Telegram API rejected a request")
        return result["result"]

    def download_photo(self, sizes: list[dict]) -> bytes:
        # Telegram даёт несколько размеров одного снимка. Берём самый чёткий в пределах лимита.
        candidates = [p for p in sizes if p.get("file_size", 0) <= MAX_PHOTO_BYTES]
        if not candidates:
            raise ValueError("Photo too large")
        photo = max(candidates, key=lambda p: p["width"] * p["height"])
        try:
            meta = self.call("getFile", {"file_id": photo["file_id"]})
            path = meta["file_path"]
            if not re.fullmatch(r"photos/[A-Za-z0-9_-]+\.jpe?g", path, re.I):
                raise ValueError("Unexpected photo path")
            if meta.get("file_size", 0) > MAX_PHOTO_BYTES:
                raise ValueError("Photo too large")
            with self._http.open(self._files + path, timeout=15) as response:
                # Лишний байт покажет превышение лимита даже при неверном размере в ответе getFile.
                image = response.read(MAX_PHOTO_BYTES + 1)
        except (HTTPException, OSError, LookupError, TypeError, ValueError, RuntimeError):
            raise ValueError("Photo unavailable") from None
        if len(image) > MAX_PHOTO_BYTES or not image.startswith(b"\xff\xd8\xff"):
            raise ValueError("Invalid photo")
        return image

    def send_user_message(self, chat_id: int, text: str, reply_markup: dict | None):
        payload = {"chat_id": chat_id, "text": text, "disable_web_page_preview": True}
        if reply_markup:
            payload["reply_markup"] = reply_markup
        return self.call("sendMessage", payload)


TRANSPORT_ERRORS = (HTTPException, OSError, RuntimeError, ValueError, LookupError, TypeError, AttributeError)


def poll_updates(api: TelegramAPI):
    """Продолжаем опрос после сетевого сбоя и подтверждаем только уже обработанные события."""
    offset = None
    delay = 3
    last_ok = None
    while True:
        request = {"timeout": 20, "allowed_updates": ["message", "callback_query"]}
        if offset is not None:
            request["offset"] = offset
        try:
            updates = api.call("getUpdates", request)
            if not isinstance(updates, list):
                raise ValueError("Invalid updates")
        except TRANSPORT_ERRORS as exc:
            detail = str(exc) if isinstance(exc, TelegramHTTPError) else type(exc).__name__
            wait = max(delay, exc.retry_after) if isinstance(exc, TelegramHTTPError) else delay
            print(f"Telegram polling failed ({detail}). Retry in {wait} s.")
            time.sleep(wait)
            delay = min(60, delay * 2)
            last_ok = None
            continue
        delay = 3
        now = time.monotonic()
        if last_ok is None or now - last_ok >= 900:
            print("Telegram polling OK")
            last_ok = now
        for update in updates:
            if not isinstance(update, dict) or type(update.get("update_id")) is not int:
                continue
            if offset is not None and update["update_id"] < offset:
                continue
            yield update
            offset = update["update_id"] + 1


def restore_polling(api: TelegramAPI, expected_username: str) -> None:
    """Снимаем вебхук только по явной настройке и после сверки имени бота."""
    if not expected_username:
        return
    name = api.call("getMe", {})["username"]
    if name.casefold() != expected_username.lstrip("@").casefold():
        raise SystemExit("Telegram bot username mismatch. Check configuration.")
    if api.call("getWebhookInfo", {}).get("url"):
        api.call("deleteWebhook", {"drop_pending_updates": False})
        print("Telegram webhook removed for polling. Queue preserved.")


def configure_profile(api: TelegramAPI) -> None:
    # Независимые настройки. Ошибка одной из них не останавливает опрос и остальные обновления.
    for method, payload in (
        ("setMyDescription", {"description": BOT_DESCRIPTION}),
        ("setMyShortDescription", {"short_description": BOT_SHORT_DESCRIPTION}),
        ("setMyCommands", {"commands": BOT_COMMANDS, "scope": {"type": "all_private_chats"}}),
    ):
        try:
            api.call(method, payload)
        except TRANSPORT_ERRORS as exc:
            detail = str(exc) if isinstance(exc, TelegramHTTPError) else type(exc).__name__
            print(f"Telegram {method} failed ({detail}).")


def send_reply(api: TelegramAPI, chat_id: int, text: str, session: Session, result) -> None:
    markup = menu_for_session(session, result)
    # Отправляем обложку только при явном старте после проверок безопасности в агенте.
    if text.strip().casefold() == "/start" and result.action == "menu":
        try:
            image = (config.ROOT / "assets" / "cover.jpg").read_bytes()
            api.upload_jpeg("sendPhoto", {
                "chat_id": chat_id, "photo": "attach://image",
                "caption": result.text, "reply_markup": markup,
            }, image)
            return
        except TRANSPORT_ERRORS:
            # При недоступной картинке пользователю остаются текст и все кнопки.
            print("Telegram welcome image unavailable.")
    api.send_user_message(chat_id, result.text, markup)


def run_bot() -> None:
    if not config.TELEGRAM_BOT_TOKEN:
        raise SystemExit("TELEGRAM_BOT_TOKEN is empty. Copy .env.example to .env and add the token from @BotFather.")
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    journal = HashJournal(config.DATA_DIR / "events.jsonl")
    if not journal.integrity_ok:
        raise SystemExit("Event journal integrity check failed. Run python verify_journal.py and inspect the broken record.")
    qwen = QwenPolisher(config.OLLAMA_ENABLED, config.OLLAMA_URL, config.OLLAMA_MODEL, config.OLLAMA_TIMEOUT_SECONDS)
    researcher = GroqClient.configured()
    agent = SkincareAgent(journal, qwen, researcher)
    api = TelegramAPI(config.TELEGRAM_BOT_TOKEN)
    if config.TELEGRAM_POLLING_BOT:
        while True:
            try:
                restore_polling(api, config.TELEGRAM_POLLING_BOT)
                break
            except TRANSPORT_ERRORS as exc:
                detail = str(exc) if isinstance(exc, TelegramHTTPError) else type(exc).__name__
                print(f"Telegram setup failed ({detail}).")
                time.sleep(max(30, exc.retry_after) if isinstance(exc, TelegramHTTPError) else 30)
    configure_profile(api)
    sessions: dict[int, Session] = {}
    handoffs: dict[str, int] = {}  # Связь номера обращения с чатом существует до перезапуска.
    print(f"Bot process started. Groq: {'enabled' if researcher.enabled else 'not configured'}. Event log stores no message text or Telegram IDs.")

    def dispatch(chat_id: int, text: str, photos: list[dict] | None = None) -> None:
        session = sessions.setdefault(chat_id, Session())
        # Загрузка отложена до проверки подписи и доступности распознавания в агенте.
        if photos:
            session, result = agent.handle_photo(lambda: api.download_photo(photos), text, session)
        else:
            session, result = agent.handle(text, session)
        sessions[chat_id] = session
        send_reply(api, chat_id, text, session, result)
        if result.handoff and config.HANDOFF_CHAT_ID:
            handoffs[result.case_id] = chat_id
            context = f"\nСообщение пользователя, переданное после явного запроса модератора:\n{result.handoff_message}" if result.handoff_message else ""
            api.call("sendMessage", {
                "chat_id": config.HANDOFF_CHAT_ID,
                "text": f"Новое обращение {result.case_id}: категория {result.category}.{context}\n\nОтветить пользователю: /reply {result.case_id} ваш текст",
            })

    for update in poll_updates(api):
        try:
            callback = update.get("callback_query")
            if callback:
                callback_message = callback.get("message", {})
                callback_chat = callback_message.get("chat", {})
                chat_id = callback_chat.get("id")
                if not chat_id or callback_chat.get("type") != "private":
                    continue
                try:
                    api.call("answerCallbackQuery", {"callback_query_id": callback["id"]})
                except TRANSPORT_ERRORS:
                    # Telegram может уже закрыть уведомление, пока бот обрабатывал фото.
                    pass
                if callback.get("data") == "q_other":
                    session = sessions.setdefault(chat_id, Session())
                    if session.stage is not None:
                        session.awaiting_text = True
                        sessions[chat_id] = session
                        try:
                            api.call("editMessageReplyMarkup", {
                                "chat_id": chat_id,
                                "message_id": callback_message.get("message_id"),
                                "reply_markup": {"inline_keyboard": []},
                            })
                        except (HTTPException, URLError, TimeoutError, OSError, RuntimeError, ValueError, KeyError):
                            pass
                        api.send_user_message(
                            chat_id,
                            "Напиши свой вариант текстом — я учту его в ответах анкеты.",
                            MAIN_KEYBOARD,
                        )
                    continue
                data = callback.get("data", "")
                session = sessions.setdefault(chat_id, Session())
                if data.startswith("q") and (session.stage is None or not data.startswith(f"q{session.stage + 1}_")):
                    continue
                if data.startswith("skin_") and session.flow != "routine_type":
                    continue
                callback_text = CALLBACK_TEXT.get(data)
                if callback_text:
                    dispatch(chat_id, callback_text)
                continue

            message = update.get("message", {})
            chat = message.get("chat", {})
            sender = message.get("from", {})
            chat_id = chat.get("id")
            sender_id = str(sender.get("id", ""))
            text = message.get("text", "")
            if not chat_id or chat.get("type") != "private":
                continue
            if text.strip().casefold() == "/myid":
                api.send_user_message(
                    chat_id,
                    f"ID этого личного чата: {chat_id}. Чтобы подключить себя модератором, впиши это число после HANDOFF_CHAT_ID= в локальном файле .env, сохрани его и перезапусти бота в PyCharm. Не отправляй сюда токены.",
                    MAIN_KEYBOARD,
                )
                continue
            if message.get("photo"):
                dispatch(chat_id, message.get("caption", ""), message["photo"])
                continue
            if not text:
                if any(key in message for key in ("document", "voice", "video", "sticker", "audio")):
                    api.send_user_message(chat_id, "Пришли названия средств текстом или выбери /analyze и отправь фото упаковки как изображение.", MAIN_KEYBOARD)
                continue
            if config.HANDOFF_CHAT_ID and sender_id == config.HANDOFF_CHAT_ID and text.startswith("/reply "):
                parts = text.split(" ", 2)
                if len(parts) == 3 and parts[1] in handoffs:
                    target_chat = handoffs[parts[1]]
                    api.send_user_message(target_chat, f"Ответ специалиста по обращению {parts[1]}:\n{parts[2]}", MAIN_KEYBOARD)
                    del handoffs[parts[1]]
                    api.send_user_message(chat_id, "Ответ отправлен.", MAIN_KEYBOARD)
                else:
                    api.send_user_message(chat_id, "Формат: /reply CASE-ID текст. ID действует до перезапуска бота.", MAIN_KEYBOARD)
                continue
            dispatch(chat_id, text)
        except TRANSPORT_ERRORS as exc:
            # Сбой доставки в один чат не должен прерывать обработку других чатов.
            detail = str(exc) if isinstance(exc, TelegramHTTPError) else type(exc).__name__
            print(f"Telegram update failed ({detail}).")
