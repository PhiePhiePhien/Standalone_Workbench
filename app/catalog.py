"""Read explicit registrations. Discovery never imports the providers."""
import json
import re
from app.unit import CONFIG
from pathlib import Path

APP = Path(__file__).resolve().parent


def unique(pairs):
    data = {}
    for key, value in pairs:
        if key in data:
            raise ValueError(f"Duplicate key: {key}")
        data[key] = value
    return data


def read(path):
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)


def catalog(root=APP):
    result = {}
    features = CONFIG["features"] if CONFIG else read(root / "registry.json")
    if not isinstance(features, list) or len(set(features)) != len(features):
        raise ValueError("Expected unique feature names")
    for feature in features:
        if not re.fullmatch("[a-z][a-z0-9_]*", feature) or feature == "workbench":
            raise ValueError(feature)
        spec = read(root / "features" / feature / "feature.json")
        if not isinstance(spec, dict) or not spec:
            raise ValueError(f"Empty feature: {feature}")
        for name, entry in spec.items():
            op = f"{feature}.{name}"
            if CONFIG and op not in CONFIG["operations"]:
                continue
            if not re.fullmatch("[a-z][a-z0-9_]*", name) or len(op) > 64:
                raise ValueError(op)
            props = entry["properties"]
            for key, field in props.items():
                if (not key.isidentifier() or key in ("session", "command_id")
                        or field["type"] not in ("string", "integer", "boolean")
                        or set(field) - {"type", "title", "description", "default", "enum",
                                         "minimum", "maximum", "minLength", "maxLength"}):
                    raise ValueError(f"Invalid property: {op}.{key}")
                if "default" in field:
                    check(key, field, field["default"])
            result[op] = {"title": entry["title"], "description": entry["description"],
                          "example": entry["example"], "shortcut": entry.get("shortcut", False),
                          "preserve_draft": entry.get("preserve_draft", False),
                          "inputSchema": {"type": "object", "properties": props,
                                          "required": [k for k in props if "default" not in props[k]],
                                          "additionalProperties": False}}
    if CONFIG and set(CONFIG['operations']) != set(result):
        raise ValueError('Unknown unit operation')
    if not result:
        raise ValueError("No operations")
    for op, entry in result.items():
        prepare(result, op, entry["example"])
    return result


def check(key, field, value):
    expected = {"string": str, "integer": int, "boolean": bool}[field["type"]]
    if type(value) is not expected:
        raise ValueError(f"{key}: expected {field['type']}")
    if "enum" in field and value not in field["enum"]:
        raise ValueError(f"{key}: invalid choice")
    if isinstance(value, str):
        value.encode("utf-8")
        size, low, high = len(value), "minLength", "maxLength"
    else:
        size, low, high = value, "minimum", "maximum"
    if size < field.get(low, size) or size > field.get(high, size):
        raise ValueError(f"{key}: out of range")


def prepare(entries, operation, props):
    if not isinstance(operation, str) or operation not in entries:
        raise ValueError("Unknown operation")
    schema = entries[operation]["inputSchema"]
    if not isinstance(props, dict) or props.keys() - schema["properties"].keys():
        raise ValueError("Invalid or unknown properties")
    values = {}
    for key, field in schema["properties"].items():
        if key not in props and key in schema["required"]:
            raise ValueError(f"Missing property: {key}")
        value = props.get(key, field.get("default"))
        check(key, field, value)
        values[key] = value
    return {"operation": operation, "props": values}
