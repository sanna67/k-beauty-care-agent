"""Необязательная правка справочного текста через локальный Ollama. Распознавание фото выполняется отдельно в groq.py."""

from __future__ import annotations

import json
import re
from http.client import HTTPException
from urllib.error import URLError
from urllib.request import Request, urlopen


URL_PATTERN = re.compile(r"https?://[^\s)]+")


class QwenPolisher:
    def __init__(self, enabled: bool, url: str, model: str, timeout: float):
        self.enabled = enabled
        self.url = url
        self.model = model
        self.timeout = timeout

    def polish(self, draft: str) -> str | None:
        if not self.enabled:
            return None
        prompt = (
            "Перефразируй текст на простом дружелюбном русском языке. "
            "Сохрани все факты, названия товаров, порядок шагов и URL буквально. "
            "Не добавляй медицинских советов, обещаний результата или новых продуктов. "
            "Верни только готовый текст.\n\nТекст:\n" + draft
        )
        body = json.dumps({
            "model": self.model,
            "stream": False,
            "think": False,
            "messages": [{"role": "user", "content": prompt}],
            "options": {"temperature": 0, "num_predict": 300},
        }).encode("utf-8")
        try:
            request = Request(self.url, data=body, headers={"Content-Type": "application/json"}, method="POST")
            with urlopen(request, timeout=self.timeout) as response:
                result = json.loads(response.read().decode("utf-8"))
            answer = result.get("message", {}).get("content", "").strip()
            if not answer or len(answer) > max(1800, len(draft) * 2):
                return None
            # Если модель изменила ссылки или их порядок, оставляем исходный ответ.
            if URL_PATTERN.findall(answer) != URL_PATTERN.findall(draft):
                return None
            return answer
        except (HTTPException, AttributeError, RecursionError, URLError, TimeoutError, OSError, ValueError, KeyError, TypeError):
            return None

