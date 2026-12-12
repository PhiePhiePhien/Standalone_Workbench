"""Default acceptance test. Start with a new state directory, never the user's DB."""
from http.client import HTTPConnection
import os
from pathlib import Path
import shutil
import threading
from http.server import ThreadingHTTPServer
from app.catalog import APP
from app.resident import Handler
import subprocess
import tempfile
import unittest

from app import connection


def browser():
    for name in ("msedge", "chromium", "chromium-browser", "google-chrome"):
        if path := shutil.which(name):
            return path
    for path in (Path(os.getenv("ProgramFiles(x86)", "")) / "Microsoft/Edge/Application/msedge.exe",
                 Path(os.getenv("ProgramFiles", "")) / "Google/Chrome/Application/chrome.exe",
                 Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")):
        if path.is_file():
            return str(path)


class Welcome(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if str(connection.HOME) != os.environ.get("WORKBENCH_HOME") or (connection.HOME / "state.db").exists():
            raise RuntimeError("Use pipe test with an empty temporary directory")
        cls.addClassCleanup(connection.stop)
        cls.info = connection.connect()

    def test_initial_guide(self):
        state = connection.send(self.info, {"action": "state"}, "gui")
        self.assertEqual(state, {"session": "default", "draft": None, "history": []})
        conn = HTTPConnection(connection.HOST, self.info["port"], timeout=5)
        conn.request("GET", "/")
        page = conn.getresponse().read().decode()
        conn.close()
        self.assertIn('<ol id="welcome">', page)
        for label in ("はじめての操作", "入力例を試す", "入力を共有する", "結果を調べる"):
            self.assertIn(label, page)
        catalog = connection.send(self.info, {"action": "catalog"}, "gui")
        first = next(iter(catalog))
        self.assertEqual(first, "guide.start")
        self.assertTrue(catalog[first]["example"]["text"])
        guide = connection.send(self.info, {"action": "guide"}, "gui")
        self.assertEqual(guide["steps"][1]["mcp_tool"], first)

    def test_rendered_guide(self):
        exe = browser()
        if not exe:
            self.skipTest("Chromium, Chrome or Edge unavailable; HTML and API only")
        # A test-only HTTP origin serves the same GUI and observes rendered DOM.
        # Edge on Windows may return no stdout for --dump-dom.
        seen = threading.Event()
        resident = self.info

        class Probe(Handler):
            def do_GET(self):
                if self.path == "/visible":
                    seen.set()
                    return self.respond({})
                if self.path == "/ui.js":
                    script = (APP / "web" / "ui.js").read_text("utf8") + """
const observe = new MutationObserver(() => {
  const guide = document.querySelector("#welcome");
  const input = document.querySelector("#prop-text");
  if (document.body.dataset.ready && guide.offsetHeight && input?.offsetWidth &&
      getComputedStyle(guide).visibility === "visible" &&
      guide.innerText.includes("入力例を試す") && input.value === "Hello, Workbench!" &&
      document.querySelector("#op").value === "guide.start") {
    observe.disconnect();
    fetch("/visible");
  }
});
observe.observe(document.body, {attributes: true});
"""
                    return self.respond(script.encode(), mime="text/javascript")
                super().do_GET()

        class Proxy:
            @staticmethod
            def call(body, source):
                return connection.send(resident, body, source)

        with ThreadingHTTPServer((connection.HOST, 0), Probe) as server:
            server.info = {"port": server.server_port, "token": "welcome-test"}
            server.guard = threading.Lock()
            server.busy, server.closing, server.gateway = 0, False, Proxy()
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
                    url = connection.address(server.info) + "/#welcome-test"
                    subprocess.run(
                        [exe, "--headless", "--disable-background-networking", "--no-first-run",
                         "--no-default-browser-check", "--disable-extensions", "--disable-gpu",
                         "--user-data-dir=" + profile, "--dump-dom", "--virtual-time-budget=3000", url],
                        capture_output=True, timeout=40, check=True)
                    self.assertTrue(seen.wait(2), "First-run guide or example input was not visible")
            finally:
                server.shutdown()
                thread.join()
