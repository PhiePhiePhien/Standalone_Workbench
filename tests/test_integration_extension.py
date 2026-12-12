"""A clean installation containing only a developer-defined operation."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from app.catalog import APP
from app.connection import send


class Extension(unittest.TestCase):
    def test_replace_all_examples(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            app = root / "app"
            shutil.copytree(APP, app, ignore=shutil.ignore_patterns("features", "__pycache__"))
            feature = app / "features" / "sample"
            feature.mkdir(parents=True)
            (app / "registry.json").write_text('["sample"]')
            (feature / "feature.json").write_text(json.dumps({
                "double": {"title": "Double", "description": "Double an integer.",
                           "properties": {"n": {"type": "integer"}}, "example": {"n": 3}}
            }))
            (feature / "provider.py").write_text("def double(n): return {'value': 2*n}")
            env = dict(os.environ, WORKBENCH_HOME=str(root / "state"))

            def run(*args, stdin=""):
                result = subprocess.run([sys.executable, "-I", "-X", "utf8", str(app / "pipe.py"), *args],
                                        env=env, input=stdin, encoding="utf8", capture_output=True, timeout=20)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                return json.loads(result.stdout.splitlines()[-1])

            try:
                self.assertEqual(list(run("discover")), ["sample.double"])
                self.assertEqual(run("cli", "run", "sample.double", "--prop", "n=3")["output"], {"value": 6})
                info = json.loads((root / "state" / "resident.json").read_text("utf8"))
                self.assertEqual(list(send(info, {"action": "catalog"}, "gui")), ["sample.double"])
                methods = [("initialize", {"protocolVersion": "2025-11-25", "capabilities": {},
                                          "clientInfo": {"name": "tests", "version": "1"}}),
                           ("tools/call", {"name": "sample.double", "arguments": {"n": 4}})]
                stdin = "".join(json.dumps({"jsonrpc": "2.0", "id": i, "method": method, "params": params})
                                + "\n" for i, (method, params) in enumerate(methods))
                result = run("mcp", stdin=stdin)
                self.assertEqual(json.loads(result["result"]["content"][0]["text"])["output"], {"value": 8})
                self.assertEqual(send(info, {"action": "state"}, "gui")["history"][0]["source"], "mcp")
            finally:
                run("resident", "stop")
