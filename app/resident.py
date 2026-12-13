"""One resident per working directory and OS user."""
import json
import os
import secrets
import sqlite3
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from app.catalog import APP
from app.connection import HOME, HOST, INFO, address, fingerprint
from app.assembly import build
from app import pubsub, web_build

ASSETS = {"/": ("index.html", "text/html"), "/ui.js": ("ui.js", "text/javascript"),
          "/language.js": ("language.js", "text/javascript"),
          "/style.css": ("style.css", "text/css")}


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(10)

    def log_message(self, *args):
        pass

    def respond(self, value, status=200, mime="application/json"):
        content = value if isinstance(value, bytes) else json.dumps(value).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(content)

    def local(self):
        origin = address(self.server.info)
        return (self.headers.get("Host") == origin.split("//")[1]
                and self.headers.get("Origin", origin) == origin)

    def do_GET(self):
        if not self.local() or self.path not in ASSETS:
            return self.respond({}, 404)
        name, mime = ASSETS[self.path]
        base = web_build.output() if name.endswith(".js") else APP / "web"
        if not (base / name).is_file():
            return self.respond({}, 404)
        self.respond((base / name).read_bytes(), mime=mime)

    def do_POST(self):
        server = self.server
        source = self.path.removeprefix("/api/")
        supplied = self.headers.get("Authorization", "").encode()
        if (not self.local() or source not in {"cli", "mcp", "gui", "control", "peer"}
                or not secrets.compare_digest(supplied, ("Bearer " + server.info["token"]).encode())):
            return self.respond({}, 403)
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 262144 or self.headers.get_content_type() != "application/json":
                raise ValueError
            body = json.loads(self.rfile.read(length).decode())
            if not isinstance(body, dict):
                raise ValueError
        except (ValueError, RecursionError):
            return self.respond({}, 400)
        with server.guard:
            if source != "peer":
                server.last = time.monotonic()
            if server.closing:
                return self.respond({}, 503)
            if source == "control":
                if body.get("action") == "stop":
                    if server.busy:
                        return self.respond({"error": {"code": "busy", "message": "Operation active"}})
                    server.closing = True
                return self.respond({"pid": os.getpid()})
            server.busy += 1
        try:
            self.respond(server.gateway.call(body, source))
        finally:
            with server.guard:
                server.busy -= 1
                if source != "peer":
                    server.last = time.monotonic()


def serve():
    os.umask(0o077)
    HOME.mkdir(parents=True, mode=0o700, exist_ok=True)
    owner = sqlite3.connect(HOME / "owner.db", timeout=0)
    try:
        owner.execute("BEGIN IMMEDIATE")
    except sqlite3.OperationalError:
        owner.close()
        return
    try:
        idle = max(1, int(os.getenv("WORKBENCH_IDLE", "900")))
        with ThreadingHTTPServer((HOST, 0), Handler) as server:
            server.daemon_threads = False
            server.timeout = .2
            server.guard = threading.Lock()
            server.gateway = build(HOME / "state.db")
            server.busy, server.closing, server.last = 0, False, time.monotonic()
            server.info = {"pid": os.getpid(), "token": secrets.token_urlsafe(32),
                           "port": server.server_port, "version": fingerprint()}
            tmp = INFO.with_suffix(".tmp")
            tmp.write_text(json.dumps(server.info), encoding="utf-8")
            tmp.replace(INFO)
            stop_subscriptions = pubsub.start(server.gateway)
            while True:
                server.handle_request()
                with server.guard:
                    if server.closing or (not server.busy and time.monotonic() - server.last >= idle):
                        server.closing = True
                        break
        stop_subscriptions()
        server.gateway.close()
    finally:
        INFO.unlink(missing_ok=True)
        owner.close()
