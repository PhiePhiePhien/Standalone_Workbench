"""Fail one of our own children while keeping the other GUI and CLI online."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest

from app.catalog import APP
from app.connection import send


class PubSub(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.base = Path(folder.name)
        self.env = dict(os.environ, WORKBENCH_HOME=folder.name)
        self.command = [sys.executable, "-I", "-X", "utf8", str(APP / "pipe.py"), "unit"]

    def cli(self, name, *args):
        result = subprocess.run([*self.command, name, *args], env=self.env,
                                capture_output=True, encoding="utf8", timeout=20)
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        return json.loads(result.stdout)

    def spawn(self, name):
        proc = subprocess.Popen([*self.command, name, "_serve"], env=self.env,
                                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL)
        self.addCleanup(self.finish, proc)
        path = self.base / "units" / name / "resident.json"
        for _ in range(120):
            self.assertIsNone(proc.poll())
            if path.exists():
                info = json.loads(path.read_text("utf8"))
                if info["pid"] == proc.pid:
                    return proc, info
            time.sleep(.05)
        self.fail(f"{name} did not start")

    @staticmethod
    def finish(proc):
        if proc.poll() is None:
            proc.terminate()
        proc.wait(timeout=5)

    def expect(self, info, count):
        for _ in range(100):
            events = send(info, {"action": "inbox"}, "gui")["events"]
            if len(events) >= count:
                self.assertEqual(len(events), count)
                return events
            time.sleep(.08)
        self.fail("No delivery")

    def test_subscriber_crash_and_replay(self):
        editor, first = self.spawn("editor")
        counter, second = self.spawn("counter")
        self.assertNotEqual(first["port"], second["port"])
        self.assertEqual(list(send(first, {"action": "bootstrap"}, "gui")["catalog"]), ["text.convert"])
        self.assertEqual(list(send(second, {"action": "bootstrap"}, "gui")["catalog"]), ["text.stats"])
        self.cli("editor", "run", "--prop", "text=one")
        self.assertEqual(self.expect(second, 1)[0]["payload"]["text"], "ONE")
        self.finish(counter)
        self.cli("editor", "run", "--prop", "text=two", "--command-id", "two")
        self.cli("editor", "run", "--prop", "text=two", "--command-id", "two")
        self.assertEqual(self.cli("editor", "resident", "status")["pid"], editor.pid)
        self.assertEqual(len(send(first, {"action": "state"}, "gui")["history"]), 2)
        counter, second = self.spawn("counter")
        events = self.expect(second, 2)
        self.assertEqual([e["payload"]["text"] for e in events], ["TWO", "ONE"])
        self.assertEqual(self.cli("counter", "cli", "inbox")["events"], events)
        self.assertEqual(send(second, {"action": "inbox", "session": "other"}, "gui")["events"], [])
        self.finish(editor)
        self.assertEqual(self.cli("counter", "run", "--prop", "text=abc")["output"]["characters"], 3)
        editor, first = self.spawn("editor")
        self.assertEqual(self.expect(first, 1)[0]["topic"], "document.counted")
        self.assertEqual(len(self.expect(second, 2)), 2)
