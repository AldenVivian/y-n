"""The state engine: derive the always-present State Header and apply per-turn state deltas.

`state_snapshot` shape (per message node, restored on rewind):
    {
      "affinity":     { "<character_id>": -100..100 },
      "flags":        { "<character_id>": ["jealous", "knows_secret"] },
      "plot":         { "act": 1, "location": "library" },
      "facts":        ["durable established facts"],
      "open_threads": ["unresolved threads"]
    }
"""

from __future__ import annotations

import copy

from app.inference.prompts import CharacterInfo, build_state_header
from app.models.db import Character, Story

DEFAULT_SNAPSHOT: dict = {
    "affinity": {},
    "flags": {},
    "plot": {"act": 1, "location": "unknown"},
    "facts": [],
    "open_threads": [],
}

_MAX_FACTS = 20
_MAX_OPEN_THREADS = 8


def _clamp(value: int, lo: int = -100, hi: int = 100) -> int:
    return max(lo, min(hi, value))


def normalize_snapshot(snapshot: dict | None) -> dict:
    snap = copy.deepcopy(DEFAULT_SNAPSHOT)
    if not snapshot:
        return snap
    snap["affinity"].update(snapshot.get("affinity") or {})
    snap["flags"].update(snapshot.get("flags") or {})
    if snapshot.get("plot"):
        snap["plot"].update(snapshot["plot"])
    snap["facts"] = list(snapshot.get("facts") or [])
    snap["open_threads"] = list(snapshot.get("open_threads") or [])
    return snap


def character_infos(characters: list[Character]) -> list[CharacterInfo]:
    return [{"id": str(c.id), "name": c.name, "persona": c.persona} for c in characters]


def compute_state_header(story: Story, characters: list[Character], snapshot: dict | None) -> str:
    snap = normalize_snapshot(snapshot)
    return build_state_header(
        title=story.title,
        premise=story.premise,
        plot=snap["plot"],
        characters=character_infos(characters),
        affinity=snap["affinity"],
        flags=snap["flags"],
        facts=snap["facts"],
        open_threads=snap["open_threads"],
    )


def apply_state_delta(prev: dict | None, delta: dict, name_to_id: dict[str, str]) -> dict:
    """Apply a model-produced delta to the previous snapshot, returning a new snapshot.

    Tolerant of malformed deltas (best-effort); unknown character names are ignored.
    """
    snap = normalize_snapshot(prev)
    delta = delta or {}

    for name, change in (delta.get("affinity_delta") or {}).items():
        cid = name_to_id.get(name)
        if cid and isinstance(change, (int, float)):
            snap["affinity"][cid] = _clamp(int(snap["affinity"].get(cid, 0) + change))

    for name, new_flags in (delta.get("add_flags") or {}).items():
        cid = name_to_id.get(name)
        if not cid or not isinstance(new_flags, list):
            continue
        current = snap["flags"].setdefault(cid, [])
        for f in new_flags:
            if isinstance(f, str) and f not in current:
                current.append(f)

    for name, rm in (delta.get("remove_flags") or {}).items():
        cid = name_to_id.get(name)
        if cid and cid in snap["flags"] and isinstance(rm, list):
            snap["flags"][cid] = [f for f in snap["flags"][cid] if f not in rm]

    plot = delta.get("plot")
    if isinstance(plot, dict):
        for k, v in plot.items():
            if v is not None:
                snap["plot"][k] = v

    for fact in delta.get("add_facts") or []:
        if isinstance(fact, str) and fact and fact not in snap["facts"]:
            snap["facts"].append(fact)
    snap["facts"] = snap["facts"][-_MAX_FACTS:]

    open_threads = delta.get("open_threads")
    if isinstance(open_threads, list):
        snap["open_threads"] = [t for t in open_threads if isinstance(t, str)][:_MAX_OPEN_THREADS]

    return snap
