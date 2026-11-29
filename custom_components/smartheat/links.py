"""Rooms that influence each other (no HA imports).

* "open": no door in between (hall – kitchen – living room). Air mixes freely:
  an open window or the front door in one room cools the others too, and
  different target temperatures make the thermostats work against each other.
* "stairs": connected by an open staircase. Warm air rises from the lower room
  to the upper one; an open window has less effect on the other room.
"""
from __future__ import annotations

KINDS = ("open", "stairs")


def normalize_links(raw: list | None, known: set[str] | None = None) -> list[dict]:
    out, seen = [], set()
    for item in raw or []:
        if not isinstance(item, dict):
            continue
        a, b = str(item.get("a") or ""), str(item.get("b") or "")
        if not a or not b or a == b or (known is not None and (a not in known or b not in known)):
            continue
        key = tuple(sorted((a, b)))
        if key in seen:
            continue
        seen.add(key)
        kind = item.get("kind") if item.get("kind") in KINDS else "open"
        share = item.get("share_windows")
        out.append({"a": a, "b": b, "kind": kind,
                    "share_windows": bool(kind == "open" if share is None else share)})
    return out


def window_group(area_id: str, links: list[dict]) -> set[str]:
    """Rooms whose open window/door also pauses this room (follows chains:
    hall – kitchen – living room)."""
    adj: dict[str, set[str]] = {}
    for link in links:
        if link.get("share_windows"):
            adj.setdefault(link["a"], set()).add(link["b"])
            adj.setdefault(link["b"], set()).add(link["a"])
    seen, todo = {area_id}, [area_id]
    while todo:
        cur = todo.pop()
        for nxt in adj.get(cur, ()):
            if nxt not in seen:
                seen.add(nxt)
                todo.append(nxt)
    seen.discard(area_id)
    return seen


def target_conflicts(links: list[dict], targets: dict[str, float | None], min_diff: float = 1.5) -> list[dict]:
    """Openly connected rooms with clearly different targets."""
    out = []
    for link in links:
        if link["kind"] != "open":
            continue
        ta, tb = targets.get(link["a"]), targets.get(link["b"])
        if ta is None or tb is None or abs(ta - tb) < min_diff:
            continue
        out.append({"a": link["a"], "b": link["b"], "ta": ta, "tb": tb})
    return out


def neighbours(area_id: str, links: list[dict]) -> list[dict]:
    """Links of one room, seen from that room."""
    out = []
    for link in links:
        if area_id in (link["a"], link["b"]):
            other = link["b"] if link["a"] == area_id else link["a"]
            out.append({**link, "other": other})
    return out
