"""When must the boiler's heating circuit run? Derived from the room schedules (no HA imports)."""
from __future__ import annotations

from .schedule import MINUTES_PER_DAY, fmt_hm

DAY_NAMES = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]
MERGE_GAP = 90          # shorter breaks are not worth switching the circuit off
MAX_PERIODS = 3         # time program of the control unit
STEP = 15
LIVING_MIN = 16.0


def comfort_periods(values: list[float], lead: int) -> list[tuple[int, int]]:
    """Periods (start incl. preheat lead, end) in which a room is to be warm."""
    low = min(values)
    if max(values) - low < 1.0:
        # the same all day: a living temperature needs heat around the clock, a cellar at 10 °C does not
        return [(0, len(values))] if low >= LIVING_MIN else []
    # "warm" = above the middle between the room's setback and comfort level (18 °C between 17 and 22 is not)
    limit = max(low + 1.0, (low + max(values)) / 2)
    out: list[tuple[int, int]] = []
    start = None
    for m, v in enumerate(values + [low]):
        if v >= limit and start is None:
            start = m
        elif v < limit and start is not None:
            out.append((max(0, start - lead), m))
            start = None
    return out


def merge(periods: list[tuple[int, int, str, str]]) -> list[list]:
    """Union of room periods: [[start, end, room that starts it, room that ends it], ...]."""
    out: list[list] = []
    for s, e, rs, re_ in sorted(periods):
        if out and s <= out[-1][1] + MERGE_GAP:
            if e > out[-1][1]:
                out[-1][1], out[-1][3] = e, re_
        else:
            out.append([s, e, rs, re_])
    while len(out) > MAX_PERIODS:                      # close the smallest gap
        gaps = [(out[i + 1][0] - out[i][1], i) for i in range(len(out) - 1)]
        _, i = min(gaps)
        out[i][1], out[i][3] = out[i + 1][1], out[i + 1][3]
        del out[i + 1]
    return out


def _end(e: int) -> str:
    e = -(-e // STEP) * STEP                         # round up to 15 min
    return "24:00" if e >= MINUTES_PER_DAY else fmt_hm(e)


def recommend(rooms: list[dict]) -> dict:
    """rooms: [{"name": str, "days": [7 lists of minute values], "lead": minutes}]."""
    days = []
    for d in range(7):
        periods = []
        for r in rooms:
            for s, e in comfort_periods(r["days"][d], r["lead"]):
                periods.append((s, e, r["name"], r["name"]))
        merged = merge(periods)
        days.append([{"start": fmt_hm(s // STEP * STEP), "end": _end(e), "first": rs, "last": re_}
                     for s, e, rs, re_ in merged])
    groups: list[dict] = []
    for i, periods in enumerate(days):
        key = [(p["start"], p["end"]) for p in periods]
        if groups and groups[-1]["key"] == key and groups[-1]["to"] == i - 1:
            groups[-1]["to"] = i
        else:
            groups.append({"key": key, "from": i, "to": i, "periods": periods})
    return {
        "days": days,
        "groups": [{"days": DAY_NAMES[g["from"]] + (f"–{DAY_NAMES[g['to']]}" if g["to"] > g["from"] else ""),
                    "periods": g["periods"]} for g in groups],
    }
