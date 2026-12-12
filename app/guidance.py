"""Read-only diagnostics and next actions. No provider or transport imports."""
import re
import traceback
from pathlib import Path

from app.catalog import APP, catalog
from app.unit import CONFIG


def guide(entries):
    first = next(iter(entries))
    steps = [
        {"action": "操作と入力例を確認する", "cli": f"discover {first}",
         "mcp": "tools/list", "gui": "操作を選ぶ"},
        {"action": "入力例を試す", "mcp_tool": first, "request": entries[first]["example"],
         "cli": f"cli run {first} " + " ".join(
             f"--prop '{k}={v}'" for k, v in entries[first]["example"].items()),
         "gui": "入力例を読み込んで実行する"},
        {"action": "保存した入力と履歴を読む", "cli": "cli state", "mcp_tool": "workbench.state"},
        {"action": "保存した入力を実行する", "cli": "cli active", "mcp_tool": "workbench.active"},
        {"action": "不具合を調べる", "cli": f"debug {first}", "mcp_tool": "workbench.debug",
         "gui": "診断を開く"}]
    if CONFIG:
        steps.append({"action": "購読した結果を確認する", "cli": "cli inbox",
                      "mcp_tool": "workbench.inbox"})
    for name, entry in entries.items():
        if entry["shortcut"]:
            steps.append({"action": entry["title"], "cli": f"cli run {name}",
                          "gui": entry["title"], "mcp_tool": name, "request": entry["example"]})
    return {"steps": steps,
        "unknown_outcome": "通信が途切れたときは再実行せず、同じ session と command_id で結果を照会します。"}


def debug(operation=None):
    info = {"checks": ["app/registry.json", "app/features/<feature>/feature.json",
                       "app/features/<feature>/provider.py"],
            "commands": ["resident status", "cli state", "cli receipt <command_id> --session <session>"],
            "notes": ["操作定義を読めない場合は checks の順に登録名と記述を確認します。",
                      "常駐処理の起動失敗時は runtime 配下の resident.log を確認します。",
                      "処理を修正した後は resident restart で変更を反映します。"]}
    try:
        entries = catalog()
        info["operations"] = list(entries)
        if operation:
            if not isinstance(operation, str) or operation not in entries:
                raise ValueError("Unknown operation")
            info["definition"] = entries[operation]
            info["provider"] = f"app/features/{operation.split('.')[0]}/provider.py"
        info["catalog_ok"] = True
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        info.update(catalog_ok=False, problem=f"{type(exc).__name__}: {exc}")
    return info


def failure(exc):
    frame = traceback.extract_tb(exc.__traceback__)[-1]
    path = Path(frame.filename).resolve()
    location = path.relative_to(APP.parent).as_posix() if path.is_relative_to(APP) else path.name
    return {"code": "operation_failed", "message": "処理中に例外が発生しました。",
            "exception": type(exc).__name__, "file": location, "line": frame.lineno,
            "function": frame.name}


def guidance(result, entries, operation=None, session="default"):
    if not isinstance(session, str) or not re.fullmatch("[a-zA-Z0-9_.-]{1,64}", session):
        session = "default"
    operation = result.get("operation", operation)
    code = result.get("error", {}).get("code")
    cid = result.get("command_id")
    actions = []
    if cid and re.fullmatch("[a-zA-Z0-9_.-]{1,64}", str(cid)):
        actions.append({"label": "同じ実行の結果を照会する", "cli": f"cli receipt {cid} --session {session}",
                        "mcp_tool": "workbench.receipt", "request": {"session": session, "command_id": cid}})
    if code == "unknown_outcome":
        result["error"]["hint"] = "再実行せず、保存済みの結果を照会してください。"
    elif code:
        op = operation if isinstance(operation, str) and operation in entries else ""
        actions.append({"label": "定義と診断手順を確認する", "cli": f"debug {op}".strip(),
                        "mcp_tool": "workbench.debug", "request": {"operation": op} if op else {}})
        if code == "invalid_input" and op:
            result["error"].update(hint="入力名、型、必須項目を入力例と照合してください。",
                                   example=entries[op]["example"])
        elif code == "operation_failed":
            result["error"]["hint"] = "例外の種類と該当行を確認してください。"
    else:
        active = "draft" in result
        action = "active" if active else "state"
        actions.append({"label": "保存した入力で実行する" if active else "共有中の入力と履歴を確認する",
                        "cli": f"cli {action} --session {session}",
                        "mcp_tool": f"workbench.{action}", "request": {"session": session}})
    result["summary"] = {"agent_guidance": {"next_actions": actions}}
    return result
