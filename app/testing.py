"""Run tests in a separate, isolated state directory and report actual outcomes."""
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
SUITES = {"welcome": ("welcome",), "fast": ("fast",), "integration": ("fast", "integration"),
          "quality": ("quality",), "full": ("welcome", "fast", "integration", "quality")}


class Results(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.passed = []

    def addSuccess(self, test):
        super().addSuccess(test)
        self.passed.append(test.id())


def run(name):
    start = time.monotonic()
    suite = unittest.TestSuite()
    for group in SUITES[name]:
        cases = unittest.defaultTestLoader.discover(str(ROOT / "tests"), f"test_{group}*.py")
        if not cases.countTestCases():
            raise RuntimeError(f"No tests for {group}")
        suite.addTests(cases)
    stream = io.StringIO()
    result = unittest.TextTestRunner(stream=stream, resultclass=Results).run(suite)
    return {"suite": name, "ok": result.wasSuccessful() and bool(result.passed),
            "seconds": round(time.monotonic() - start, 3), "total": result.testsRun,
            "passed": result.passed, "skipped": [(t.id(), why) for t, why in result.skipped],
            "failures": [{"test": t.id(), "detail": trace[-1600:]}
                         for t, trace in result.failures + result.errors]}


def main(args):
    name = args[0] if args else "welcome"
    if name not in SUITES or len(args) > 1:
        print(json.dumps({"suites": list(SUITES)}))
        return 2
    with tempfile.TemporaryDirectory() as folder:
        os.environ.pop("WORKBENCH_UNIT", None)
        os.environ["WORKBENCH_HOME"] = folder
        result = run(name)
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result["ok"] else 1
