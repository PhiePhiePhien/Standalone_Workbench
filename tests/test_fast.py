import unittest
from unittest.mock import patch

from app.catalog import catalog, prepare
from app.assembly import build
from app.guidance import debug
from app.mcp import tools


class Contract(unittest.TestCase):
    def test_examples_and_tools(self):
        entries = catalog()
        available = {tool["name"]: tool for tool in tools(entries)}
        for name, entry in entries.items():
            prepare(entries, name, entry["example"])
            fields = available[name]["inputSchema"]["properties"]
            self.assertEqual(set(fields) - {"session", "command_id"}, set(entry["example"]) |
                             set(entry["inputSchema"]["properties"]))

    def test_invalid_input(self):
        for props in ({}, {"text": 2}, {"text": "x", "unknown": 1}, {"text": "x", "mode": "bad"}):
            with self.assertRaises(ValueError):
                prepare(catalog(), "text.convert", props)

    def test_debug_when_catalog_is_broken(self):
        with patch("app.guidance.catalog", side_effect=ValueError("bad manifest")):
            report = debug()
        self.assertFalse(report["catalog_ok"])
        self.assertIn("bad manifest", report["problem"])
        self.assertTrue(report["checks"])


class Gateway(unittest.TestCase):
    def setUp(self):
        gateway = build(":memory:")
        self.addCleanup(gateway.close)
        self.call = gateway.call

    def test_cross_surface_and_isolation(self):
        self.call({"action": "save", "operation": "text.convert", "props": {"text": "hi"}}, "gui")
        result = self.call({"action": "active"}, "mcp")
        self.assertEqual(result["output"]["text"], "HI")
        self.assertEqual(self.call({"action": "state"}, "cli")["history"], [result])
        self.assertFalse(self.call({"action": "state", "session": "other"}, "cli")["history"])

    def test_no_double_execution(self):
        body = dict(action="run", operation="text.stats", props={"text": "a"}, command_id="one")
        first = self.call(body, "mcp")
        self.assertEqual(first, self.call(body, "cli"))
        self.assertIn("error", self.call(dict(body, props={"text": "b"}), "gui"))
        self.assertEqual(len(self.call({"action": "state"}, "cli")["history"]), 1)

    def test_invalid_does_not_overwrite(self):
        result = self.call(dict(action="validate", operation="guide.start", props={}), "gui")
        self.assertIn("example", result["error"])
        self.assertIsNone(self.call({"action": "state"}, "cli")["draft"])

    def test_bug_diagnostic(self):
        result = self.call(dict(action="run", operation="guide.start",
                                props={"scenario": "bug", "text": "x"}), "cli")
        self.assertEqual(result["error"]["exception"], "RuntimeError")
        self.assertTrue(result["error"]["file"].endswith("provider.py"))
        action = result["summary"]["agent_guidance"]["next_actions"][0]
        self.assertEqual(result, self.call(dict(action="receipt", **action["request"]), "mcp"))
