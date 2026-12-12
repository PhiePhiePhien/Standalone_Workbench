"""Composition root. Only explicitly registered features are imported."""
from importlib import import_module
import inspect

from app.catalog import catalog
from app.gateway import CommandGateway
from app.storage import SQLiteStore


def bind(entries):
    providers = {}
    for op, item in entries.items():
        feature, name = op.split(".")
        handler = getattr(import_module(f"app.features.{feature}.provider"), name)
        fields = item["inputSchema"]["properties"]
        signature = inspect.signature(handler)
        if set(signature.parameters) != set(fields):
            raise ValueError(f"Signature mismatch: {op}")
        signature.bind(**fields)
        providers[op] = handler
    return providers


def build(path):
    entries = catalog()
    return CommandGateway(entries, bind(entries), SQLiteStore(path))
