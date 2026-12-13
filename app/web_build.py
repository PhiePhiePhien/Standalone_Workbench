"""Compile TypeScript on demand, outside the source tree."""
import hashlib
import os
from pathlib import Path
import subprocess
import tempfile

from app.catalog import APP

ROOT = APP.parent
WEB = APP / "web"


def output(source=WEB):
    digest = hashlib.sha256()
    files = [ROOT / "runtime.yaml", WEB / "tsconfig.json", source / "tsconfig.json",
             *source.glob("*.ts")]
    for path in sorted(set(files)):
        digest.update(path.relative_to(ROOT).as_posix().encode())
        digest.update(path.read_bytes())
    return ROOT / "runtime" / "web" / digest.hexdigest()[:24]


def compile_web(source=WEB):
    destination = output(source)
    if destination.is_dir() and any(destination.glob("*.js")):
        return destination
    launcher = (["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                 str(ROOT / "bin/lib/pipe.ps1")] if os.name == "nt" else ["bash", str(ROOT / "bin/pipe.sh")])
    destination.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        target = Path(tmp) / "dist"
        process = subprocess.run(
            [*launcher, "tool", "tsc", "--project", str(source / "tsconfig.json"),
             "--outDir", str(target), "--pretty", "false"],
            cwd=ROOT, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            encoding="utf8", errors="replace")
        if process.returncode:
            raise RuntimeError("TypeScript build failed: " + process.stdout.strip())
        try:
            target.rename(destination)
        except OSError:
            if not destination.is_dir():
                raise
    return destination
