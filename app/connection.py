"""Loopback discovery and authenticated client. Never resubmit a command."""
import getpass
import hashlib
import json
import os
import subprocess
import sys
import time
from http.client import HTTPConnection, HTTPException
from pathlib import Path
from uuid import uuid4

from app.catalog import APP
from app.unit import CONFIG, NAME
from app.guidance import guidance

USER = hashlib.sha256(getpass.getuser().encode()).hexdigest()[:16]
# The CLI may be invoked from anywhere. The child starts in the project root.
BASE = (APP.parent / os.environ.get("WORKBENCH_HOME", f"runtime/{USER}")).resolve()
HOME = BASE / "units" / NAME if NAME else BASE
INFO = HOME / "resident.json"
HOST = "127.0.0.1"


def fingerprint():
    h = hashlib.sha256(sys.version.encode())
    for path in sorted(APP.rglob("*")):
        parts = path.relative_to(APP).parts
        if parts[0] == "units" and path.stem != NAME:
            continue
        if CONFIG and (path.name == "registry.json" or
                       (parts[0] == "features" and len(parts) > 2 and parts[1] not in CONFIG["features"])):
            continue
        if path.suffix in {".py", ".json", ".ts", ".css", ".html"} and path.is_file():
            h.update(path.relative_to(APP).as_posix().encode())
            h.update(path.read_bytes())
    return h.hexdigest()


def address(info):
    return f"http://{HOST}:{info['port']}"


def send(info, body, source, timeout=30):
    conn = HTTPConnection(HOST, info["port"], timeout=timeout)
    try:
        conn.request("POST", "/api/" + source, body=json.dumps(body).encode(),
                     headers={"Authorization": "Bearer " + info["token"],
                              "Content-Type": "application/json"})
        reply = conn.getresponse()
        if reply.status != 200:
            raise ConnectionError(f"Resident HTTP {reply.status}")
        return json.loads(reply.read())
    finally:
        conn.close()


def current():
    try:
        info = json.loads(INFO.read_text("utf-8"))
        if send(info, {"action": "ping"}, "control", 2)["pid"] == info["pid"]:
            return info
    except (OSError, KeyError, ValueError, HTTPException):
        pass
    return None


def connect():
    info = current()
    if not info:
        HOME.mkdir(mode=0o700, parents=True, exist_ok=True)
        flags = {"start_new_session": True}
        if os.name == "nt":
            flags = {"creationflags": subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP}
        with (HOME / "resident.log").open("ab") as log:
            child = subprocess.Popen(
                [sys.executable, "-I", "-X", "utf8", str(APP / "pipe.py"), "_serve"],
                stdin=subprocess.DEVNULL, stdout=log, stderr=log, cwd=APP.parent, **flags)
        for _ in range(100):
            time.sleep(.05)
            info = current()
            if info or child.poll() not in (None, 0):
                break
    if not info:
        raise ConnectionError(f"Resident unavailable. See {HOME / 'resident.log'}")
    if info["version"] != fingerprint():
        raise ConnectionError("Sources changed. Run resident restart")
    return info


def invoke(body, source):
    info = connect()
    if body["action"] in ("active", "run"):
        body.setdefault("command_id", uuid4().hex)
    try:
        return send(info, body, source, timeout=180)
    except (OSError, HTTPException, ValueError):
        session = body.get("session", "default")
        return guidance({"error": {"code": "unknown_outcome", "message": "通信が途切れました。"},
                         "command_id": body.get("command_id"), "session": session}, {}, session=session)


def stop():
    info = current()
    if info:
        reply = send(info, {"action": "stop"}, "control")
        if "error" in reply:
            return reply
        for _ in range(100):
            if not INFO.exists():
                if os.name == "nt":
                    # Wait for inherited log handles to close before removing test state.
                    import _winapi
                    try:
                        handle = _winapi.OpenProcess(0x00100000, False, info["pid"])
                    except OSError:
                        break
                    try:
                        _winapi.WaitForSingleObject(handle, 3000)
                    finally:
                        _winapi.CloseHandle(handle)
                break
            time.sleep(.05)
        else:
            raise ConnectionError("Shutdown pending")
    return {"running": False}
