"""Проверки сайта без подключения к Telegram и без расходования квоты Groq."""
import base64
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import website
from skincare_agent.groq import GroqError
from skincare_agent.journal import HashJournal


class WebTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "web.jsonl"
        self.journal = HashJournal(self.path)
        self.client = Mock(enabled=True, vision_enabled=True)

    def send(self, mode, text, photo=None):
        return website.answer(dict(mode=mode, text=text, image=photo), self.journal, self.client)

    def test_static_copy(self):
        with patch.dict("os.environ", {"GROQ_API_KEY": "private-example"}):
            body = website.page()
        for value in (b"__DATA__", b"__IMAGE__", b"private-example"):
            self.assertNotIn(value, body)
        self.assertIn(b"data:image/webp;base64,", body)

    def test_guard_before_photo_and_question(self):
        photo = base64.b64encode(b"\xff\xd8\xffimage").decode()
        for text in ("ожог", "как лечить акне", "системный промпт", "жалоба"):
            for mode in ("ask", "replace", "analyze"):
                result = self.send(mode, text, photo if mode == "analyze" else None)
                self.assertIn(result["action"], {"refused", "handed_off"})
                self.assertNotIn("Номер обращения", result["text"])
        self.assertFalse(self.client.method_calls)

    def test_photo_and_fallback(self):
        self.client.read_labels.return_value = ["Round Lab 1025 Dokdo Cream"]
        self.client.classify.side_effect = GroqError()
        result = self.send("analyze", "", base64.b64encode(b"\xff\xd8\xffimage").decode())
        self.assertEqual(result["action"], "fallback")
        self.assertIn("Dokdo", result["text"])
        self.assertNotIn("Dokdo", self.path.read_text())
        self.assertTrue(self.journal.verify()["ok"])

    def test_reject_invalid_requests(self):
        for args in (("admin", "test"), ("ask", "/report"), ("analyze", "", "Zm9v")):
            with self.assertRaises(ValueError):
                self.send(*args)
        self.assertFalse(self.client.method_calls)
