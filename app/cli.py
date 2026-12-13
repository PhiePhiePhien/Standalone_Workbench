"""CLI adapter. Only 'start' prints a browser URL containing the access key."""
import argparse
import json
import sys
import webbrowser
from uuid import uuid4

from app import connection
from app.unit import CONFIG
from app.catalog import catalog
from app.guidance import debug, guidance, guide


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise ValueError(message)


def parse(args):
    parser = Parser(prog="pipe cli")
    commands = parser.add_subparsers(dest="action", required=True)
    for name in ("discover", "schema"):
        commands.add_parser(name).add_argument("operation", nargs="?")
    for name in ("state", "inbox", "run", "save", "active", "receipt"):
        cmd = commands.add_parser(name)
        cmd.add_argument("--session", default="default")
        if name in ("run", "save"):
            cmd.add_argument("operation")
            cmd.add_argument("--prop", action="append", default=[])
        if name in ("run", "active"):
            cmd.add_argument("--command-id", default=uuid4().hex)
        if name == "receipt":
            cmd.add_argument("command_id")
    body = vars(parser.parse_args(args))
    if "prop" in body:
        props = {}
        entries = catalog()
        fields = entries[body["operation"]]["inputSchema"]["properties"]
        for pair in body.pop("prop"):
            key, sep, value = pair.partition("=")
            if not sep or key in props:
                raise ValueError("Expected unique name=value")
            props[key] = value if fields.get(key, {}).get("type", "string") == "string" else json.loads(value)
        body["props"] = props
    return body


def execute(args):
    plain = args[1:] if args[:1] == ["cli"] else args
    if plain == ["guide"]:
        return guide(catalog())
    if plain[:1] == ["debug"] and len(plain) <= 2:
        return debug(*plain[1:])
    if not args or args[0] == "start":
        parser = Parser(prog="pipe start")
        parser.add_argument("--no-browser", action="store_true")
        options = parser.parse_args(args[1:])
        from app.web_build import compile_web
        compile_web()
        info = connection.connect()
        url = connection.address(info) + "/#" + info["token"]
        if not options.no_browser:
            webbrowser.open(url)
        return {"url": url, "pid": info["pid"]}
    if args[0] == "resident":
        if args[1:] in (["stop"], ["restart"]):
            result = connection.stop()
            if args[1] == "stop" or "error" in result:
                return result
            info = connection.connect()
        elif args[1:] == ["status"]:
            info = connection.current()
        else:
            raise ValueError("Expected resident status|stop|restart")
        return {"running": bool(info), "pid": info and info["pid"]}
    if CONFIG and plain[:1] == ["run"] and (len(plain) == 1 or plain[1].startswith("--")):
        plain = ["run", CONFIG["operations"][0], *plain[1:]]
    body = parse(plain)
    if body["action"] in ("discover", "schema"):
        entries = catalog()
        return entries[body["operation"]] if body["operation"] else entries
    return connection.invoke(body, "cli")


def main(args):
    if args == ["mcp"]:
        from app.mcp import serve
        return serve()
    try:
        result = execute(args)
    except (ValueError, KeyError) as error:
        result = guidance({"error": {"code": "invalid_input", "message": str(error)}}, {})
    except (OSError, RuntimeError) as error:
        result = guidance({"error": {"code": "connection", "message": str(error)}}, {})
    print(json.dumps(result, ensure_ascii=False))
    code = result.get("error", {}).get("code")
    return 0 if not code else {"operation_failed": 1, "invalid_input": 2}.get(code, 3)
