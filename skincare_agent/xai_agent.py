"""Optional Grok helper for text-based skincare research."""

from __future__ import annotations

import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


SYSTEM_INSTRUCTIONS = (
    "Ты помощник по косметическому уходу, а не врач. Работай только с названиями средств, "
    "которые пользователь написал текстом. Используй веб-поиск "
    "и отдавай приоритет официальному сайту производителя и маркировке товара. Не выдумывай "
    "состав, не ставь диагнозы, не обещай эффект и не советуй лечение. Объясняй, что составы "
    "могут меняться и нужно сверить упаковку. Предлагай только осторожные общие варианты; "
    "при аллергии, сыпи, боли или сильном раздражении прекращай подбор и советуй обратиться "
    "к специалисту. В конце добавь ссылки на использованные источники, если они доступны."
)


class XAIError(RuntimeError):
    """Raised when Grok is not configured or cannot return an answer."""


class XAIResearcher:
    def __init__(self, api_key: str, endpoint: str, model: str, timeout: float = 45.0):
        self.api_key = api_key.strip()
        self.endpoint = endpoint
        self.model = model
        self.timeout = timeout

    @property
    def enabled(self) -> bool:
        return bool(self.api_key)

    def analyze_text(self, text: str) -> str:
        return self._request(text)

    def _request(self, content: str | list[dict]) -> str:
        if not self.enabled:
            raise XAIError("XAI_API_KEY is not configured")
        payload = {
            "model": self.model,
            "store": False,
            "max_output_tokens": 700,
            "tools": [{"type": "web_search"}],
            "input": [
                {"role": "system", "content": SYSTEM_INSTRUCTIONS},
                {"role": "user", "content": content},
            ],
        }
        request = Request(
            self.endpoint,
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urlopen(request, timeout=self.timeout) as response:
                result = json.loads(response.read().decode("utf-8"))
        except (HTTPError, URLError, TimeoutError, OSError, ValueError) as exc:
            # Never include the request URL or exception payload; either can expose secrets.
            raise XAIError(type(exc).__name__) from None

        texts: list[str] = []
        citations: list[tuple[str, str]] = []
        for item in result.get("output", []):
            for part in item.get("content", []):
                if part.get("type") == "output_text" and part.get("text"):
                    texts.append(part["text"].strip())
                for annotation in part.get("annotations", []):
                    if annotation.get("type") in {"url_citation", "url_citation_annotation"}:
                        url = annotation.get("url") or annotation.get("uri")
                        title = annotation.get("title") or url
                        if url and url.startswith("https://"):
                            citations.append((title, url))
        answer = "\n\n".join(text for text in texts if text)
        unique: list[tuple[str, str]] = []
        seen: set[str] = set()
        for title, url in citations:
            if url not in seen:
                seen.add(url)
                unique.append((title, url))
        if unique:
            answer += "\n\nИсточники:\n" + "\n".join(f"• {title}: {url}" for title, url in unique[:5])
        if not answer:
            raise XAIError("empty_response")
        return answer[:3800]
