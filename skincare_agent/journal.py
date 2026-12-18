"""Журнал обезличенных событий с проверкой цепочки хэшей SHA-256."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ZERO_HASH = "0" * 64


def _canonical(value: dict[str, Any]) -> bytes:
    # Для одинаковых полей порядок ключей и пробелы должны совпадать при записи и проверке.
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


class HashJournal:
    def __init__(self, path: Path):
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.touch(exist_ok=True)
        result = self.verify()
        self.integrity_ok = result["ok"]

    def _records(self) -> list[dict[str, Any]]:
        records = []
        for line in self.path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                records.append(json.loads(line))
        return records

    def verify(self) -> dict[str, Any]:
        previous = ZERO_HASH
        count = 0
        try:
            for index, record in enumerate(self._records(), start=1):
                # Сначала сверяем связь с предыдущим событием, затем хэш самой записи.
                if record.get("prev_hash") != previous:
                    return {"ok": False, "records": count, "broken_at": index}
                payload = {key: value for key, value in record.items() if key != "hash"}
                digest = hashlib.sha256(_canonical(payload)).hexdigest()
                if record.get("hash") != digest:
                    return {"ok": False, "records": count, "broken_at": index}
                previous = digest
                count += 1
            return {"ok": True, "records": count, "broken_at": None}
        except (OSError, json.JSONDecodeError, TypeError, AttributeError):
            return {"ok": False, "records": count, "broken_at": count + 1}

    def append(self, case_id: str, category: str, action: str) -> dict[str, Any]:
        if not self.integrity_ok:
            raise ValueError("The event journal failed verification; refusing to append.")
        records = self._records()
        previous = records[-1]["hash"] if records else ZERO_HASH
        # В журнал попадают только технические поля и случайный номер обращения.
        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "case_id": case_id,
            "category": category,
            "action": action,
            "prev_hash": previous,
        }
        record = dict(payload, hash=hashlib.sha256(_canonical(payload)).hexdigest())
        with self.path.open("a", encoding="utf-8", newline="\n") as handle:
            handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
        return record

    def report(self) -> dict[str, Any]:
        records = self._records()
        return {
            "total": len(records),
            "by_category": dict(sorted(Counter(row["category"] for row in records).items())),
            "by_action": dict(sorted(Counter(row["action"] for row in records).items())),
            "integrity": self.verify(),
        }

