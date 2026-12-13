import json
from http.client import HTTPConnection
import os
import subprocess
import sys
import unittest

from app import connection
from app.catalog import APP
from app.web_build import compile_web


def launch(*args, stdin=""):
    completed = subprocess.run([sys.executable, "-I", "-X", "utf8", str(APP / "pipe.py"), *args],
                               input=stdin, capture_output=True, encoding="utf8", timeout=30)
    if completed.returncode:
        raise AssertionError(completed.stderr or completed.stdout)
    return [json.loads(line) for line in completed.stdout.splitlines()]


class Integration(unittest.TestCase):
    def setUp(self):
        self.assertIn("WORKBENCH_HOME", os.environ, "Run through pipe test")
        self.assertEqual(str(connection.HOME), os.environ["WORKBENCH_HOME"])
        self.addCleanup(connection.stop)
        self.info = connection.connect()

    def test_loopback(self):
        compile_web()
        for method, path, headers, status in [
            ("GET", "/", {}, 200), ("GET", "/ui.js", {}, 200),
            ("GET", "/resident.json", {}, 404), ("POST", "/api/gui", {}, 403),
            ("GET", "/", {"Host": "other"}, 404),
            ("POST", "/api/gui", {"Origin": "null"}, 403)
        ]:
            conn = HTTPConnection(connection.HOST, self.info["port"], timeout=4)
            conn.request(method, path, headers=headers)
            reply = conn.getresponse()
            self.assertEqual(reply.status, status)
            self.assertNotIn(self.info["token"].encode(), reply.read())
            conn.close()

    def test_gui_mcp_cli_restart(self):
        draft = {"action": "save", "operation": "text.convert", "props": {"text": "Hello 世界"}}
        connection.send(self.info, draft, "gui")
        requests = [
            {"id": 1, "method": "initialize", "params": {"protocolVersion": "2025-11-25",
             "capabilities": {}, "clientInfo": {"name": "tests", "version": "1"}}},
            {"method": "notifications/initialized"},
            {"id": 2, "method": "tools/list"},
            {"id": 3, "method": "tools/call", "params": {"name": "workbench.active",
                                                        "arguments": {"command_id": "sample"}}}]
        data = "".join(json.dumps(dict(r, jsonrpc="2.0")) + "\n" for r in requests)
        init, listing, result = launch("mcp", stdin=data)
        self.assertIn("tools", init["result"]["capabilities"])
        self.assertIn("guide.start", [tool["name"] for tool in listing["result"]["tools"]])
        output = json.loads(result["result"]["content"][0]["text"])
        self.assertEqual(output["output"]["text"], "HELLO 世界")
        self.assertEqual(output["source"], "mcp")
        self.assertEqual(launch("cli", "receipt", "sample")[0], output)
        connection.stop()
        self.assertEqual(launch("cli", "state")[0]["history"], [output])
        reply = launch("cli", "run", "text.stats", "--prop", "text=日本")[0]
        self.assertEqual(reply["output"]["utf8_bytes"], 6)
        self.assertEqual(connection.invoke({"action": "state"}, "gui")["history"][0], reply)
