"""Groq Chat Completions using only the standard library."""

from __future__ import annotations

import json
from http.client import HTTPException
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from . import config


class NoRedirect(HTTPRedirectHandler):
    """Credentials and image data must stay on the configured service."""

    def redirect_request(self, *args, **kwargs):
        return None


class GroqError(RuntimeError):
    """Only fixed error codes may leave this module."""


class GroqClient:
    endpoint = "https://api.groq.com/openai/v1/chat/completions"

    def __init__(self, api_key: str, model: str, vision_model: str = "",
                 web_search: bool = False, timeout: float = 30):
        self._key = api_key.strip()
        self.model = model
        self.vision_model = vision_model
        self.web_search = web_search and model in {"openai/gpt-oss-120b", "openai/gpt-oss-20b"}
        self.timeout = timeout
        self._http = build_opener(NoRedirect())

    @classmethod
    def configured(cls) -> GroqClient:
        return cls(config.GROQ_API_KEY, config.GROQ_MODEL, config.GROQ_VISION_MODEL,
                   config.GROQ_WEB_SEARCH, config.GROQ_TIMEOUT_SECONDS)

    @property
    def enabled(self) -> bool:
        return bool(self._key and self.model)

    @property
    def vision_enabled(self) -> bool:
        return self.enabled and bool(self.vision_model)

    def _chat(self, system: str, content: str | list, *, search: bool = False) -> str:
        vision = isinstance(content, list)
        if not self.enabled or (vision and not self.vision_enabled):
            raise GroqError("unconfigured")
        payload = {
            "model": self.vision_model if vision else self.model,
            "messages": [{"role": "system", "content": system},
                         {"role": "user", "content": content}],
            "max_completion_tokens": 4096,
        }
        if search and self.web_search and not vision:
            payload.update(tools=[{"type": "browser_search"}], tool_choice="required")
        try:
            request = Request(self.endpoint, data=json.dumps(payload).encode(),
                              headers={"Authorization": "Bearer " + self._key,
                                       "Content-Type": "application/json",
                                       "User-Agent": "KBeautyCareAgent/1.0"})
            with self._http.open(request, timeout=self.timeout) as response:
                choice = json.loads(response.read(2_000_000))["choices"][0]
            text = choice["message"]["content"]
            if choice.get("finish_reason") != "stop" or not isinstance(text, str) or not text.strip():
                raise GroqError("incomplete")
            if self._key in text or "<think>" in text:
                raise GroqError("invalid_output")
            return text.strip()
        except HTTPError as exc:
            raise GroqError(f"http_{exc.code}") from None
        except (HTTPException, OSError, ValueError, LookupError, TypeError, AttributeError, RecursionError):
            raise GroqError("unavailable") from None
