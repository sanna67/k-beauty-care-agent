"""Проверка цепочки событий. Код выхода 1 означает, что целостность нарушена."""

from skincare_agent import config
from skincare_agent.journal import HashJournal


if __name__ == "__main__":
    result = HashJournal(config.DATA_DIR / "events.jsonl").verify()
    print("OK" if result["ok"] else "BROKEN", result)
    raise SystemExit(0 if result["ok"] else 1)

