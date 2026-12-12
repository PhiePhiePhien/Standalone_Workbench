import json
from pathlib import Path
import subprocess
import sys

from app.outcome import ReportedFailure


def run(suite):
    entry = Path(__file__).resolve().parents[2] / "pipe.py"
    process = subprocess.run([sys.executable, "-I", "-X", "utf8", str(entry), "test", suite],
                             stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8", timeout=150)
    if process.returncode not in (0, 1) or not process.stdout:
        print(process.stderr, file=sys.stderr, flush=True)
        raise ReportedFailure("runner_failed", "resident.log を確認してください。",
                              {"exit_code": process.returncode})
    result = json.loads(process.stdout)
    if not result["ok"]:
        raise ReportedFailure("check_failed", "試験の失敗箇所を確認してください。", result)
    return result
