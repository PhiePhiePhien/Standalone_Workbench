"""Only the resident builds the provider table and writes workbench state."""
import json
import re
import threading
from uuid import uuid4

from app.catalog import prepare
from app.unit import CONFIG, NAME
from app.outcome import ReportedFailure
from app.guidance import debug, failure, guidance, guide


def identifier(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-zA-Z0-9_.-]{1,64}", value):
        raise ValueError("Invalid session or command_id")
    return value


class CommandGateway:
    def __init__(self, entries, handlers, store):
        self.entries, self.handlers, self.store = entries, handlers, store
        self.lock = threading.Lock()

    def close(self):
        self.store.close()

    def call(self, body, source):
        try:
            with self.lock, self.store.transaction():
                return self.dispatch(body, source)
        except ValueError as error:
            return guidance({"error": {"code": "invalid_input", "message": str(error)}},
                            self.entries, body.get("operation"), body.get("session"))

    def cursor(self, publisher):
        with self.lock:
            return self.store.cursor(publisher)

    def receive(self, publisher, topics, batch):
        with self.lock, self.store.transaction():
            if self.store.cursor(publisher) != {"stream": batch["stream"], "after": batch["after"]}:
                self.store.receive(publisher, topics, batch)

    def dispatch(self, body, source):
        session = identifier(body.get("session", "default"))
        action = body.get("action")
        if source == "peer":
            if action != "events" or not NAME:
                raise ValueError("No event stream")
            return dict(publisher=NAME, **self.store.events(body["stream"], body["after"], body["topics"]))
        if action == "bootstrap":
            return {"catalog": self.entries, "name": NAME, "unit": CONFIG}
        if action == "inbox":
            return {"events": self.store.inbox(session)}
        if action == "guide":
            return guide(self.entries)
        if action == "debug":
            return debug(body.get("operation"))
        if action == "validate":
            return prepare(self.entries, body.get("operation"), body.get("props"))
        if action == "catalog":
            return self.entries
        if action == "receipt":
            cid = identifier(body.get("command_id"))
            receipt = self.store.receipt(session, cid)
            if receipt is None:
                raise ValueError("Unknown command_id")
            return receipt
        draft = self.store.draft(session)
        if action == "state":
            return {"session": session, "draft": draft, "history": self.store.history(session)}
        if action not in ("run", "save", "active"):
            raise ValueError("Unknown action")

        cid = identifier(body.get("command_id", uuid4().hex))
        request = {"action": action}
        if action != "active":
            request.update(operation=body.get("operation"), props=body.get("props", {}))
        encoded = json.dumps(request, sort_keys=True, allow_nan=False)
        if action != "save":
            old = self.store.receipt(session, cid, encoded)
            if old is not None:
                return old
        if action == "active" and draft is None:
            raise ValueError("No saved input")
        data = draft if action == "active" else request
        command = prepare(self.entries, data["operation"], data["props"])
        if action == "save" or not self.entries[command["operation"]].get("preserve_draft"):
            self.store.save(session, command)
        if action == "save":
            return guidance({"session": session, "draft": command}, self.entries, session=session)

        result = dict(command, command_id=cid, source=source, session=session)
        try:
            output = self.handlers[command["operation"]](**command["props"])
            if len(json.dumps(output, allow_nan=False)) > 131072:
                raise ValueError("Output too large")
            result["output"] = output
        except ReportedFailure as exc:
            result.update(error=exc.error, output=exc.output)
        except Exception as exc:
            result["error"] = failure(exc)
        guidance(result, self.entries, session=session)
        self.store.record(session, cid, encoded, result)
        topic = CONFIG.get("publish", {}).get(command["operation"])
        if topic and "error" not in result:
            self.store.publish(topic, result)
        return result
