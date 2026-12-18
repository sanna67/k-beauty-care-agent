"""Независимый веб-вход в тот же агент. Запуск из корня проекта через python website.py."""
import base64
import json
import os
import threading
import time
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory

from skincare_agent import agent, analysis, knowledge
from skincare_agent.agent import Session, SkincareAgent
from skincare_agent.groq import GroqClient
from skincare_agent.journal import HashJournal

WEB = Path(__file__).parent / "web"


def page():
    # Собираем один HTML для сервера и скачивания. Только публичные справочные данные.
    with TemporaryDirectory() as tmp:
        bot = SkincareAgent(HashJournal(Path(tmp) / 'events.jsonl'))
        data = dict(
            routines=[bot.start_known_type(t)[1].text for t in
                      ('сухая', 'жирная', 'комбинированная', 'нормальная')],
            faq=knowledge.FAQ, products=list(knowledge.PRODUCTS.values()),
            roles=analysis.ROLES, keywords=analysis.KEYWORDS,
            danger=agent.SAFETY_MARKERS, medical=agent.MEDICAL_MARKERS,
            injection=agent.INJECTION_MARKERS, complaint=agent.COMPLAINT_MARKERS)
    return ((WEB / 'index.html').read_text(encoding='utf8')
            .replace('__DATA__', json.dumps(data, ensure_ascii=False).replace('<', r'\u003c'))
            .replace('__IMAGE__', base64.b64encode((WEB / 'spring.webp').read_bytes()).decode())
            .encode())


def answer(payload, journal, client):
    mode, text = payload['mode'], payload['text']
    if not isinstance(text, str) or len(text) > 2000 or mode not in ('ask', 'replace', 'analyze'):
        raise ValueError
    bot = SkincareAgent(journal, researcher=client)
    if payload.get('image'):
        raw = base64.b64decode(payload['image'], validate=True)
        if mode != 'analyze' or len(raw) > 3000000 or not raw.startswith(b'\xff\xd8\xff'):
            raise ValueError
        _, result = bot.handle_photo(lambda: raw, text, Session(flow='analysis'))
    else:
        if not text.strip() or text.strip().startswith('/'):
            raise ValueError
        flow = {'replace': 'replacement', 'analyze': 'analysis', 'ask': None}[mode]
        _, result = bot.handle(text, Session(flow=flow))
    # На сайте нет очереди модератора Telegram.
    reply = result.text.split("\n\nНомер обращения")[0] if result.handoff else result.text
    return dict(text=reply, action=result.action)


# Ограничиваем использование общей квоты и параллельную запись в отдельный журнал.
lock = threading.Lock()
requests = deque()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, code, body=b'', mime='application/json'):
        self.send_response(code)
        self.send_header('Content-Type', mime)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Frame-Options', 'DENY')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.end_headers()
        if self.command != 'HEAD':
            self.wfile.write(body)

    def do_GET(self):
        path = self.path.split('?')[0]
        if path in ('/', '/seoul.html'):
            self.send(200, html, 'text/html; charset=utf-8')
        else:
            self.send(404)

    do_HEAD = do_GET

    def do_POST(self):
        if self.path != '/api' or self.headers.get_content_type() != 'application/json':
            return self.send(400)
        try:
            n = int(self.headers.get('Content-Length', '0'))
            if not 0 < n <= 4050000:
                return self.send(413)
            self.connection.settimeout(15)
            payload = json.loads(self.rfile.read(n))
            if not isinstance(payload, dict):
                return self.send(400)
            if not lock.acquire(timeout=2):
                return self.send(429)
            try:
                now = time.monotonic()
                while requests and now - requests[0] >= 60:
                    requests.popleft()
                if len(requests) >= 8:
                    return self.send(429)
                requests.append(now)
                result = answer(payload, journal, client)
            finally:
                lock.release()
        except (ValueError, KeyError, TypeError, RecursionError):
            return self.send(400)
        except Exception:
            return self.send(503)
        self.send(200, json.dumps(result).encode())


if __name__ == '__main__':
    html = page()
    client = GroqClient.configured()
    journal = HashJournal(Path('data/web-events.jsonl'))
    if not journal.integrity_ok:
        raise SystemExit('Web journal integrity error')
    ThreadingHTTPServer(('0.0.0.0', int(os.getenv('PORT', '8080'))), Handler).serve_forever()
