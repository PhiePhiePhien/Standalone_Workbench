"""Each named application has a local manifest. Peers need not be installed."""
import json
import os
from pathlib import Path
import re


def valid(name):
    return isinstance(name, str) and bool(re.fullmatch("[a-z][a-z0-9_]{0,31}", name))


def load(name):
    if not valid(name):
        raise ValueError("Invalid unit name")
    path = Path(__file__).parent / "units" / f"{name}.json"
    data = json.loads(path.read_text("utf8"))
    if (not data["operations"] or not set(data["publish"]).issubset(data["operations"])
            or any(not valid(peer) or peer == name for peer in data["subscribe"])):
        raise ValueError("Invalid unit manifest")
    return data


NAME = os.getenv("WORKBENCH_UNIT", "")
CONFIG = load(NAME) if NAME else {}
