import ast
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

from app.catalog import APP, catalog
from app.assembly import bind

ROOT = APP.parent


def copy_launcher(root, win):
    relative = Path("bin/lib/pipe.ps1" if win else "bin/pipe.sh")
    target = root / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes((ROOT / relative).read_bytes())
    if win:
        target = root / "bin/pipe.cmd"
        target.write_bytes((ROOT / "bin/pipe.cmd").read_bytes())
        return [str(target)]
    return ["bash", str(target)]


class Quality(unittest.TestCase):
    def test_urls_and_digests(self):
        manifest = dict(line.split(": ", 1) for line in (ROOT / "runtime.yaml").read_text().splitlines()
                        if line and not line.startswith("#"))
        direct = ("git", "cmake", "ninja", "rg", "pkg-config", "ffmpeg")
        for tool in direct:
            self.assertEqual(manifest[f"tool-{tool}"], tool)
        for prefix in ("", "node-", "uv-", *(name + "-" for name in direct)):
            for system in ("windows", "linux", "macos"):
                for arch in ("x64", "arm64"):
                    key = f"{prefix}{system}-{arch}"
                    self.assertRegex(manifest[key + "-url"], r"^https://\S+$")
                    self.assertRegex(manifest[key + "-sha256"], r"^[0-9a-f]{64}$")
        self.assertRegex(manifest["typescript-url"], r"^https://\S+$")
        self.assertRegex(manifest["typescript-sha256"], r"^[0-9a-f]{64}$")
        for base in (APP, ROOT / "bin"):
            for path in base.rglob("*"):
                if path.suffix in (".sh", ".ps1", ".cmd", ".py", ".json", ".html", ".ts", ".js", ".css"):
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

    def test_tool_dispatch_without_python(self):
        # No app directory, no PBS URLs, and no runtime or network required.
        win = os.name == "nt"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "work folder"
            launcher = copy_launcher(root, win)
            aliases = [line for line in (ROOT / "runtime.yaml").read_text().splitlines()
                       if line.startswith("tool-")]
            (root / "runtime.yaml").write_text("\n".join(aliases) + "\n")
            cmd = [*launcher, "tool"]
            names = subprocess.check_output(cmd + ["list"], text=True, timeout=15).splitlines()
            self.assertEqual(set(names), {"node", "npm", "npx", "tsc", "uv", "uvx", "git",
                                          "cmake", "ninja", "ffmpeg", "pkg-config", "rg"})
            for args in (["unknown"], ["node", "--version"]):
                result = subprocess.run(cmd + args, capture_output=True, timeout=15)
                self.assertNotEqual(result.returncode, 0)
            self.assertFalse((root / "runtime").exists())

    def test_moved_tool_without_network(self):
        win = os.name == "nt"
        os_name = "windows" if win else "macos" if sys.platform == "darwin" else "linux"
        arch = "arm64" if platform.machine().lower() in ("arm64", "aarch64") else "x64"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "before"
            launcher = copy_launcher(root, win)
            config = (ROOT / "runtime.yaml").read_text("utf8")
            (root / "runtime.yaml").write_text(config, encoding="utf8")
            tools = root / "runtime/tools"
            paths = {
                "git": "cmd" if win else "bin",
                "pkg-config": "bin",
                "cmake": "CMake.app/Contents/bin" if os_name == "macos" else "bin",
                "ninja": "bin" if os_name == "linux" else "",
                "rg": "",
                "ffmpeg": "",
            }
            for name, directory in paths.items():
                digest = re.search(rf"{name}-{os_name}-{arch}-sha256: ([a-f0-9]+)", config)[1]
                folder = tools / f"{name}-{digest[:16]}" / directory
                folder.mkdir(parents=True)
                if win:
                    shutil.copyfile(shutil.which("where.exe"), folder / f"{name}.exe")
                else:
                    probe = folder / name
                    probe.write_text('#!/bin/sh\ntest "$1" = "probe argument"\n')
                    probe.chmod(0o755)
            moved = root.rename(Path(tmp) / "移動 先")
            launcher[-1] = str(moved / Path(launcher[-1]).relative_to(root))
            env = dict(os.environ, HTTPS_PROXY="http://127.0.0.1:1", https_proxy="http://127.0.0.1:1",
                       NO_PROXY="", no_proxy="")
            for name in paths:
                with self.subTest(tool=name):
                    args = ["/Q", name + ".exe"] if win else ["probe argument"]
                    subprocess.run([*launcher, "tool", name, *args], cwd=tmp,
                                   env=env, timeout=15, check=True)
            self.assertEqual(len(list((moved / "runtime/tools").iterdir())), len(paths))
            self.assertEqual(list((moved / "runtime").iterdir()), [moved / "runtime/tools"])

    def test_proxy_overlay(self):
        win = os.name == "nt"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "app").mkdir()
            launcher = copy_launcher(root, win)
            (root / "runtime.yaml").write_bytes((ROOT / "runtime.yaml").read_bytes())
            (root / "proxy.yaml").write_text("HTTP_PROXY:\nHTTPS_PROXY: override\nNO_PROXY: extra\n")
            (root / "app" / "pipe.py").write_text(
                'import os\nprint(os.getenv("HTTP_PROXY"),os.getenv("HTTPS_PROXY"),os.getenv("NO_PROXY"))')
            if win:
                import _winapi
                _winapi.CreateJunction(str(ROOT / "runtime"), str(root / "runtime"))
            else:
                (root / "runtime").symlink_to(ROOT / "runtime", target_is_directory=True)
            env = dict(os.environ, HTTP_PROXY="keep", HTTPS_PROXY="old", NO_PROXY="existing")
            if not win:
                env.pop("http_proxy", None)
            try:
                output = subprocess.check_output(launcher, text=True, env=env, timeout=25)
            finally:
                if win:
                    os.rmdir(root / "runtime")
            self.assertIn("keep override ", output)
            for item in ("existing", "extra", "127.0.0.1"):
                self.assertIn(item, output)
