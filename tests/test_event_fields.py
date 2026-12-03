"""Events only grow (hearing spec): no event type or field is ever renamed or removed.

tests/data/event_fields.json pins every event type a reader can get (the hearing's 12 and the
runner's hearing_stopped) and every field path in its data, walked from the JSON schema, so the
check follows the data as it is sent and stored, not the Python class names. A path is written
with "." between fields, "[]" for the items of a list and "{}" for the values of a dict.

To add a field on purpose: give it a default, then add its path to the pinned file in the same
pull request (the failure message below lists the paths to add).
"""

import json
from pathlib import Path

from pydantic import TypeAdapter

from verdikt.runner import RunnerEvent

PINNED = Path(__file__).parent / "data" / "event_fields.json"


def _resolve(schema: dict, defs: dict) -> dict:
    while "$ref" in schema:
        schema = defs[schema["$ref"].rsplit("/", 1)[-1]]
    return schema


def _walk(schema: dict, defs: dict, prefix: str, out: dict[str, bool]) -> None:
    """Record each field path under `prefix` as {path: required in its model}."""
    schema = _resolve(schema, defs)
    for option in schema.get("anyOf", []) + schema.get("oneOf", []):
        _walk(option, defs, prefix, out)
    if schema.get("type") == "array" and "items" in schema:
        _walk(schema["items"], defs, prefix + "[]", out)
    if isinstance(schema.get("additionalProperties"), dict):
        _walk(schema["additionalProperties"], defs, prefix + "{}", out)
    required = set(schema.get("required", []))
    for name, field in schema.get("properties", {}).items():
        path = f"{prefix}.{name}" if prefix else name
        out[path] = out.get(path, False) or name in required
        _walk(field, defs, path, out)


def current_event_fields() -> dict[str, dict[str, bool]]:
    """Each event type, with each field path in its data and whether that field is required."""
    schema = TypeAdapter(RunnerEvent).json_schema()
    defs = schema["$defs"]
    events = {}
    for event_type, ref in schema["discriminator"]["mapping"].items():
        fields: dict[str, bool] = {}
        _walk({"$ref": ref}, defs, "", fields)
        events[event_type] = fields
    return events


def pinned() -> dict[str, list[str]]:
    return json.loads(PINNED.read_text())


def _topmost_new_path(path: str, known: set[str]) -> str:
    """The shortest prefix of `path` that is not pinned: the field that was actually added."""
    cuts = [i for i, char in enumerate(path) if char == "."] + [len(path)]
    for cut in cuts:
        prefix = path[:cut].removesuffix("[]").removesuffix("{}")
        if prefix not in known:
            return prefix
    return path


def new_paths_without_default(current, pins) -> list[str]:
    problems = []
    for event_type, fields in current.items():
        known = set(pins.get(event_type, []))
        for path in fields:
            if path in known:
                continue
            added = _topmost_new_path(path, known)
            if fields.get(added, False):
                problems.append(f"{event_type}: {added}")
    return sorted(set(problems))


def test_nothing_pinned_is_removed():
    current = current_event_fields()

    missing = [
        f"{event_type}: {path}"
        for event_type, paths in pinned().items()
        for path in paths
        if path not in current.get(event_type, {})
    ]
    assert not missing, f"Event types or fields were renamed or removed: {missing}"


def test_a_new_field_has_a_default():
    current, pins = current_event_fields(), pinned()

    assert not new_paths_without_default(current, pins), (
        f"New event fields must have a default: {new_paths_without_default(current, pins)}"
    )
    unpinned = sorted(
        f"{event_type}: {path}"
        for event_type, fields in current.items()
        for path in fields
        if path not in pins.get(event_type, [])
    )
    assert not unpinned, f"Add these new paths to {PINNED.name}: {unpinned}"


def test_the_pinned_list_covers_every_type():
    pins = pinned()

    assert len(pins) == 13
    assert "hearing_stopped" in pins
    assert set(pins) == set(current_event_fields())


def test_the_check_catches_a_removed_field_and_a_new_one_without_default():
    # The checks above on a small bad example, so a broken check cannot pass silently.
    pins = {"text": ["speaker_key", "text", "type", "usage", "usage.model"]}
    current = {
        "text": {
            "speaker_key": True,
            "type": False,
            "usage": False,
            "usage.model": True,
            "usage.client_attempts": False,  # new, with a default: fine
            "extra": True,  # new, required: not allowed
            "added": False,  # new optional parent...
            "added.inner": True,  # ...whose required child is fine
        }
    }

    assert [p for p in pins["text"] if p not in current["text"]] == ["text"]
    assert new_paths_without_default(current, pins) == ["text: extra"]
