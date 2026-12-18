"""Загрузка настроек бота и моделей из окружения и локального файла."""

from __future__ import annotations

import os
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"


def load_dotenv(path: Path | None = None) -> None:
    """Настройки процесса имеют приоритет над локальными значениями."""
    env_path = path or ROOT / ".env"
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8-sig").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


load_dotenv()

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
HANDOFF_CHAT_ID = os.getenv("HANDOFF_CHAT_ID", "").strip()
OLLAMA_ENABLED = os.getenv("OLLAMA_ENABLED", "false").lower() in {"1", "true", "yes", "on"}
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434/api/chat").strip()
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen3:4b").strip()
try:
    OLLAMA_TIMEOUT_SECONDS = min(8.0, max(1.0, float(os.getenv("OLLAMA_TIMEOUT_SECONDS", "7"))))
except ValueError:
    OLLAMA_TIMEOUT_SECONDS = 7.0

# Модели можно менять независимо. Адрес API фиксирован в клиенте Groq.
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip()
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b").strip()
GROQ_VISION_MODEL = os.getenv("GROQ_VISION_MODEL", "qwen/qwen3.8-27b").strip()
GROQ_WEB_SEARCH = os.getenv("GROQ_WEB_SEARCH", "true").lower() in {"1", "true", "yes", "on"}
GROQ_TIMEOUT_SECONDS = 30

# Только для выделенного бота, когда владелец переводит его с вебхука на опрос.
TELEGRAM_POLLING_BOT = os.getenv("TELEGRAM_POLLING_BOT", "").strip()
