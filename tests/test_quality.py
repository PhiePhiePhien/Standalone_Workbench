import ast
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

from app.catalog import APP, catalog
from app.assembly import bind

ROOT = APP.parent


class Quality(unittest.TestCase):
    def test_urls_and_digests(self):
        manifest = dict(line.split(": ", 1) for line in (ROOT / "runtime.yaml").read_text().splitlines()
                        if line and not line.startswith("#"))
        for system in ("windows", "linux", "macos"):
            for arch in ("x64", "arm64"):
                key = f"{system}-{arch}"
                self.assertRegex(manifest[key + "-url"], r"^https://\S+$")
                self.assertRegex(manifest[key + "-sha256"], r"^[0-9a-f]{64}$")
        for base in (APP, ROOT / "bin"):
            for path in base.rglob("*"):
                if path.suffix in (".sh", ".ps1", ".py", ".json", ".html", ".js", ".css"):
                    self.assertNotRegex(path.read_text("utf8"), r"https://[a-zA-Z0-9]", str(path))

    def test_dependencies(self):
        bind(catalog())
        for path in APP.rglob("*.py"):
            source = path.read_text("utf8")
            self.assertLessEqual(len(source.splitlines()), 300, str(path))
            for node in ast.walk(ast.parse(source)):
                if isinstance(node, ast.ImportFrom):
                    mod = node.module or ""
                    if path.name in {"cli.py", "mcp.py"}:
                        self.assertFalse(mod.startswith(("app.gateway", "app.features", "app.resident")))
                    if "features" in path.parts:
                        self.assertFalse(mod.startswith(("app.cli", "app.mcp", "app.resident")))

    def test_proxy_overlay(self):
        win = os.name == "nt"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "bin").mkdir()
            (root / "app").mkdir()
            name = "pipe.ps1" if win else "pipe.sh"
            launcher = root / "bin" / name
            launcher.write_bytes((ROOT / "bin" / name).read_bytes())
            (root / "runtime.yaml").write_bytes((ROOT / "runtime.yaml").read_bytes())
            (root / "proxy.yaml").write_text("HTTP_PROXY:\nHTTPS_PROXY: override\nNO_PROXY: extra\n")
            (root / "app" / "pipe.py").write_text(
                'import os\nprint(os.getenv("HTTP_PROXY"),os.getenv("HTTPS_PROXY"),os.getenv("NO_PROXY"))')
            prefix = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File"] if win else ["bash"]
            if win:
                import _winapi
                _winapi.CreateJunction(str(ROOT / "runtime"), str(root / "runtime"))
            else:
                (root / "runtime").symlink_to(ROOT / "runtime", target_is_directory=True)
            env = dict(os.environ, HTTP_PROXY="keep", HTTPS_PROXY="old", NO_PROXY="existing")
            if not win:
                env.pop("http_proxy", None)
            try:
                output = subprocess.check_output([*prefix, str(launcher)], text=True, env=env, timeout=25)
            finally:
                if win:
                    os.rmdir(root / "runtime")
            self.assertIn("keep override ", output)
            for item in ("existing", "extra", "127.0.0.1"):
                self.assertIn(item, output)
