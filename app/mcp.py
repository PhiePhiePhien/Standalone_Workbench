"""MCP stdio transport, with no log messages on stdout."""
import json
import sys

from app.catalog import catalog
from app.connection import invoke
from app.guidance import debug, guide

VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
IDENTIFIER = {"type": "string", "pattern": "^[a-zA-Z0-9_.-]{1,64}$"}


def tools(entries):
    for name, desc, props in (
        ("workbench.guide", "初回の操作手順を読む。", {}),
        ("workbench.debug", "操作の定義と診断手順を読む。", {"operation": {"type": "string"}})
    ):
        yield {"name": name, "description": desc, "inputSchema": {
            "type": "object", "properties": props, "additionalProperties": False}}
    for name, spec in entries.items():
        schema = spec["inputSchema"]
        yield {"name": name, "description": spec["description"],
               "inputSchema": {**schema, "properties": {**schema["properties"],
                               "session": IDENTIFIER, "command_id": IDENTIFIER}}}
    for action, description in [
            ("state", "保存した入力と直近の結果を取得する。"),
            ("inbox", "購読している処理から受け取った結果を読む。"),
            ("active", "保存した入力で実行する。"),
            ("receipt", "実行時の command_id から結果を取得する。")]:
        props = {"session": IDENTIFIER}
        if action not in ("state", "inbox"):
            props["command_id"] = IDENTIFIER
        yield {"name": "workbench." + action, "description": description,
               "inputSchema": {"type": "object", "properties": props,
                               "required": ["command_id"] if action == "receipt" else [],
                               "additionalProperties": False}}


def call(entries, params):
    name = params["name"]
    args = params.get("arguments", {})
    if not isinstance(args, dict):
        raise ValueError
    args = args.copy()
    if name == "workbench.guide" and not args:
        return {"content": [{"type": "text", "text": json.dumps(guide(entries), ensure_ascii=False)}]}
    if name == "workbench.debug" and not args.keys() - {"operation"}:
        return {"content": [{"type": "text", "text": json.dumps(debug(**args), ensure_ascii=False)}]}
    body = {"session": args.pop("session", "default")}
    if "command_id" in args:
        body["command_id"] = args.pop("command_id")
    if name in entries:
        body.update(action="run", operation=name, props=args)
    elif name in ("workbench.state", "workbench.inbox", "workbench.active", "workbench.receipt") and not args:
        body["action"] = name.split(".")[1]
    else:
        raise ValueError
    try:
        result = invoke(body, "mcp")
    except OSError as exc:
        result = {"error": {"code": "connection", "message": str(exc)}}
    return {"content": [{"type": "text", "text": json.dumps(result, ensure_ascii=False)}],
            "isError": "error" in result}


def serve():
    entries = catalog()
    initialized = False
    for line in sys.stdin.buffer:
        reply = {"jsonrpc": "2.0", "id": None}
        try:
            req = json.loads(line.decode("utf-8"))
            if not isinstance(req, dict) or req.get("jsonrpc") != "2.0" or "method" not in req:
                raise ValueError
            if "id" not in req:
                continue
            reply["id"] = req["id"]
            method, params = req["method"], req.get("params", {})
            if method == "initialize":
                version = params["protocolVersion"]
                reply["result"] = {"protocolVersion": version if version in VERSIONS else VERSIONS[0],
                                   "capabilities": {"tools": {}},
                                   "serverInfo": {"name": "Standalone_Workbench", "version": "1.0.0"}}
                initialized = True
            elif method == "ping":
                reply["result"] = {}
            elif not initialized:
                reply["error"] = {"code": -32002, "message": "Initialize first"}
            elif method == "tools/list":
                reply["result"] = {"tools": list(tools(entries))}
            elif method == "tools/call":
                reply["result"] = call(entries, params)
            else:
                reply["error"] = {"code": -32601, "message": "Method not found"}
        except (json.JSONDecodeError, UnicodeDecodeError):
            reply["error"] = {"code": -32700, "message": "Parse error"}
        except (KeyError, TypeError, ValueError, AttributeError):
            reply["error"] = {"code": -32602, "message": "Invalid parameters"}
        print(json.dumps(reply), flush=True)
