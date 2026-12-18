"""Проверка реальных запросов к Groq на примерах без личных данных."""

from __future__ import annotations

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from skincare_agent.agent import SkincareAgent
from skincare_agent.analysis import parse_list
from skincare_agent.groq import GroqClient, GroqError
from skincare_agent.journal import HashJournal


def main() -> int:
    parser = argparse.ArgumentParser(description="Live Groq smoke test with synthetic prompts")
    parser.add_argument("--photo", type=Path, help="Optional JPEG of product packaging only")
    args = parser.parse_args()
    client = GroqClient.configured()
    if not client.enabled:
        print("SKIP — Groq credentials or text model missing")
        return 2
    try:
        # Проверка не должна увеличивать счётчики рабочего журнала.
        with TemporaryDirectory() as tmp:
            journal = HashJournal(Path(tmp) / "events.jsonl")
            agent = SkincareAgent(journal, researcher=client)
            _, result = agent.handle("Зачем нужны церамиды в креме?")
            if result.action != "ai_answer" or len(result.text) < 15:
                print("FAIL — no usable Groq answer")
                return 1
            print("OK — Groq free-form question")
        items = client.classify(parse_list("Round Lab 1025 Dokdo Cleanser"))
        if items[0].role != "cleanser":
            return 1
        print("OK — product research" + (" with required browser_search" if client.web_search else " offline search disabled"))
        if args.photo:
            if not client.vision_enabled or args.photo.stat().st_size > 3_000_000:
                raise GroqError("photo_unavailable")
            data = args.photo.read_bytes()
            if not data.startswith(b"\xff\xd8\xff"):
                raise GroqError("jpeg_required")
            client.read_labels(data)
            print("OK — Vision returned product labels")
        else:
            print("SKIP — supply --photo with a product-only JPEG to test Vision")
    except (GroqError, OSError):
        print("FAIL — product or Vision check failed")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
