"""Loopback-only HTTP API and a small, self-hosted dashboard."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

from .engine import snapshot
from .evaluation import checked, Incomplete
from .corpus import Public

STATIC = Path(__file__).with_name("static")
FILES = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
         "/style.css": ("style.css", "text/css"), "/teams.svg": ("teams.svg", "image/svg+xml")}


def make_server(store, port):
    class Handler(BaseHTTPRequestHandler):
        def respond(self, payload, status=200, content_type="application/json"):
            if not isinstance(payload, bytes):
                payload = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode()
            self.send_response(status)
            self.send_header("Content-Type", f"{content_type}; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'")
            self.end_headers()
            self.wfile.write(payload)

        def do_GET(self):
            self.dispatch(False)

        def do_POST(self):
            self.dispatch(True)

        def dispatch(self, post):
            host = self.headers.get("Host")
            if host not in {f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}"}:
                return self.respond({"error": "仅允许本机访问"}, 403)
            path = urlsplit(self.path).path
            try:
                if not post and path in FILES:
                    file, mime = FILES[path]
                    return self.respond((STATIC / file).read_bytes(), content_type=mime)
                if post:
                    if (self.headers.get_content_type() != "application/json" or
                            self.headers.get("Origin", f"http://{host}") != f"http://{host}"):
                        return self.respond({"error": "仅接收同源 JSON 请求"}, 403)
                    length = int(self.headers.get("Content-Length", 0))
                    if not 0 < length <= 32000:
                        raise ValueError("请求大小不正确")
                    data = json.loads(self.rfile.read(length))
                    if not isinstance(data, dict):
                        raise ValueError("需要 JSON 对象")
                if path == "/api/runs":
                    return self.respond(store.create(data.get("seed", 42)) if post else store.list())
                match = re.fullmatch(r"/api/runs/(\d+)(?:/(step|rollback|review|adjudicate))?", path)
                if not match or bool(match[2]) != post:
                    return self.respond({"error": "未找到资源"}, 404)
                run_id, action = int(match[1]), match[2]
                if not action:
                    return self.respond(store.get(run_id))
                if action == "review":
                    text = data["text"]
                    if not isinstance(text, str) or not text.strip() or len(text) > 2000:
                        raise ValueError("仅支持 1 至 2000 字的纯文本")
                    return self.respond(checked(Public(text), snapshot(store.get(run_id), data.get("version"))))
                return self.respond(store.apply(run_id, action, data))
            except (ValueError, Incomplete) as exc:
                self.respond({"error": str(exc)}, 400)
            except (KeyError, TypeError, AttributeError, OverflowError):
                self.respond({"error": "请求字段不正确"}, 400)

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


def serve(store, port):
    with make_server(store, port) as server:
        if not store.list():
            store.finish(store.create())
        print(f"投顾风控演练场  http://127.0.0.1:{server.server_port}  按 Ctrl+C 停止", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
