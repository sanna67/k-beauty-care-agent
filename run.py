"""Запуск Telegram-бота или диалога в консоли без подключения к Telegram."""

from __future__ import annotations

import argparse
from pathlib import Path

from skincare_agent import config
from skincare_agent.groq import GroqClient
from skincare_agent.agent import Session, SkincareAgent
from skincare_agent.journal import HashJournal
from skincare_agent.qwen import QwenPolisher
from skincare_agent.telegram_bot import run_bot


def run_demo() -> None:
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    journal = HashJournal(config.DATA_DIR / "events.jsonl")
    if not journal.integrity_ok:
        raise SystemExit("Event journal integrity check failed; run python verify_journal.py first.")
    qwen = QwenPolisher(config.OLLAMA_ENABLED, config.OLLAMA_URL, config.OLLAMA_MODEL, config.OLLAMA_TIMEOUT_SECONDS)
    agent = SkincareAgent(journal, qwen, GroqClient.configured())
    # В демо один собеседник. В Telegram отдельное состояние хранится для каждого чата.
    session = Session()
    print("Демо. Введите /menu, /analyze, /report или :quit. Переписка не сохраняется в журнал.")
    while True:
        try:
            text = input("Вы: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nЗавершено.")
            return
        if text == ":quit":
            return
        session, response = agent.handle(text, session)
        print(f"Агент: {response.text}\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--demo", action="store_true", help="run a local demo without a Telegram token")
    args = parser.parse_args()
    if args.demo:
        run_demo()
    else:
        run_bot()

