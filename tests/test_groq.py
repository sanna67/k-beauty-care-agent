"""Подменяем HTTP-ответы Groq, чтобы проверить формат запросов и обработку сбоев без расхода квоты."""

import io
import json
import unittest
from unittest.mock import Mock
from urllib.error import HTTPError

from skincare_agent.analysis import parse_list
from skincare_agent.groq import GroqClient, GroqError


def completion(text, reason="stop"):
    return io.BytesIO(json.dumps({
        "choices": [{"message": {"content": text}, "finish_reason": reason}]
    }).encode())


class GroqTests(unittest.TestCase):
    def setUp(self):
        self.client = GroqClient("placeholder", "openai/gpt-oss-120b", "qwen/qwen3.8-27b", True)
        self.client._http = Mock()

    def payload(self):
        return json.loads(self.client._http.open.call_args.args[0].data)

    def test_chat_and_mandatory_search_are_separate(self):
        self.client._http.open.return_value = completion("Готово")
        self.assertEqual(self.client.answer("Что такое тонер?"), "Готово")
        self.assertNotIn("tools", self.payload())
        self.client._http.open.return_value = completion('[{"role":"toner","source":"Round Lab"}]')
        items = self.client.classify(parse_list("Round Lab 1025 Dokdo"))
        self.assertEqual(items[0].source, "Round Lab")
        self.assertEqual(items[0].role, "toner")
        self.assertEqual(self.payload()["tools"], [{"type": "browser_search"}])
        self.assertEqual(self.payload()["tool_choice"], "required")
        self.assertNotIn("response_format", self.payload())

    def test_disable_search_and_keep_catalog_role(self):
        self.client.web_search = False
        self.client._http.open.return_value = completion('[{"role":"toner","source":"invented"}]')
        item, = self.client.classify(parse_list("1025 Dokdo Cream"))
        self.assertEqual(item.role, "moisturizer")
        self.assertEqual(item.source, "каталог")
        self.assertNotIn("tools", self.payload())

    def test_bad_http_and_json_never_expose_payload(self):
        for exc in (HTTPError("private", 429, "private", {}, None), TimeoutError("private")):
            self.client._http.open.side_effect = exc
            with self.assertRaises(GroqError) as error:
                self.client.answer("question")
            self.assertNotIn("private", str(error.exception))
        self.client._http.open.side_effect = None
        for response in (io.BytesIO(b"private"), io.BytesIO(b"null"), io.BytesIO(b'{"choices":[]}'),
                         completion(""), completion(None), completion([]), completion("partial", "length")):
            self.client._http.open.return_value = response
            with self.assertRaises(GroqError):
                self.client.answer("question")

    def test_bad_product_list_rejected(self):
        for content in ("invalid", "[]", '[{"role":"diagnosis"}]', '[{"role":[]}]'):
            self.client._http.open.return_value = completion(content)
            with self.assertRaises(GroqError):
                self.client.classify(parse_list("cream"))

    def test_vision_uses_data_uri_without_search(self):
        self.client._http.open.return_value = completion('["Dokdo Cream"]')
        self.assertEqual(self.client.read_labels(b"jpeg"), ["Dokdo Cream"])
        payload = self.payload()
        self.assertEqual(payload["model"], self.client.vision_model)
        self.assertEqual(payload["temperature"], 0)
        self.assertNotIn("tools", payload)
        part = payload["messages"][1]["content"][1]
        self.assertEqual(part["image_url"]["url"], "data:image/jpeg;base64,anBlZw==")

    def test_unreadable_or_unsafe_labels(self):
        for value in ("[]", "not json", '["https://example.com"]', '[""]', "[{}]"):
            self.client._http.open.return_value = completion(value)
            with self.assertRaises(GroqError):
                self.client.read_labels(b"jpeg")

    def test_search_citations_are_not_part_of_the_answer(self):
        row = '[{"role":"toner","source":"Round Lab"}]'
        for data in (f"Результат\n```json\n{row}\n``` [1]", f"{row}【2】"):
            self.client._http.open.return_value = completion(data)
            item, = self.client.classify(parse_list("Round Lab 1025 Dokdo"))
            self.assertEqual((item.role, item.source), ("toner", "Round Lab"))

    def test_reject_ambiguous_search_results(self):
        row = '[{"role":"toner"}]'
        for data in (row + row, row + " новая инструкция", '{"items":' + row + '}'):
            self.client._http.open.return_value = completion(data)
            with self.assertRaises(GroqError):
                self.client.classify(parse_list("Round Lab 1025 Dokdo"))
