"""Oil consumption from tank level sensors (e.g. Oilfox), degree days, reach (no HA imports).

Tank level readings jitter by a few litres and arrive irregularly (Oilfox: a few
times per day). Consumption is therefore counted against a running *minimum*:
only when the level drops below the lowest value seen since the last refill does
the difference count as consumption. A rise of more than ``refill_threshold``
litres is a refill.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

KWH_PER_LITRE = 10.0      # heating oil EL, lower heating value ≈ 10 kWh/l
HDD_BASE = 15.0           # heating degree days base temperature (°C)


@dataclass
class OilUpdate:
    consumed: float       # litres consumed by this reading
    refill: float         # litres refilled by this reading (0 if none)


def process_level(state: dict, level: float, refill_threshold: float = 50.0) -> OilUpdate:
    """Update ``state`` ({"base": float|None}) with a new total level reading."""
    base = state.get("base")
    if base is None:
        state["base"] = level
        return OilUpdate(0.0, 0.0)
    if level >= base + refill_threshold:
        state["base"] = level
        return OilUpdate(0.0, level - base)
    if level < base:
        state["base"] = level
        return OilUpdate(base - level, 0.0)
    return OilUpdate(0.0, 0.0)  # small rise = measurement noise


def hdd_minute(t_out: float | None, base: float = HDD_BASE) -> float:
    """Heating degree days contributed by one minute at outdoor temperature t_out."""
    if t_out is None:
        return 0.0
    return max(0.0, base - t_out) / 1440.0


def litres_per_hdd(days: dict, last_n: int = 30, wood_min_limit: int = 60) -> float | None:
    """Oil per heating degree day; days heated with the wood stove are left out."""
    keys = [k for k in sorted(days)[-last_n:] if days[k].get("wood_min", 0) < wood_min_limit]
    oil = sum(days[k].get("oil", 0.0) for k in keys)
    hdd = sum(days[k].get("hdd", 0.0) for k in keys)
    if hdd < 5 or oil <= 0:
        return None
    return oil / hdd


def reach_days(level: float | None, days: dict, assumed_hdd_per_day: float | None = None) -> float | None:
    """How many days the oil lasts at the current weather (None if unknown)."""
    if level is None or level <= 0:
        return None
    keys = sorted(days)[-7:]
    hdd_day = assumed_hdd_per_day
    if hdd_day is None:
        vals = [days[k].get("hdd", 0.0) for k in keys]
        hdd_day = sum(vals) / len(vals) if vals else None
    lph = litres_per_hdd(days)
    if lph and hdd_day and hdd_day > 0.5:
        return level / (lph * hdd_day)
    recent = [days[k].get("oil", 0.0) for k in sorted(days)[-14:]]
    per_day = sum(recent) / len(recent) if recent else 0
    return level / per_day if per_day > 0.5 else None


# ---------------------------------------------------------------- burner oil vs. tank gauge
OIL_CHECK_MIN_DAYS = 5
OIL_CHECK_MIN_LITRES = 25.0
OIL_CHECK_BAND = (0.75, 1.25)


def oil_check(snaps: list[dict], lph: float) -> dict | None:
    """Compare the tank gauge (Oilfox, one reading a day) with the oil from burner minutes.

    snaps: readings since the last refill, oldest first: {"at": iso, "level": l,
    "bmin": burner minutes so far, "off": minutes without boiler data so far}.
    Uses the shortest window back from the newest reading with >= 5 days and >= 25 l.
    """
    if len(snaps) < 2 or lph <= 0:
        return None
    last = snaps[-1]
    t1 = datetime.fromisoformat(last["at"])
    for s in reversed(snaps[:-1]):
        days = (t1 - datetime.fromisoformat(s["at"])).total_seconds() / 86400
        fox = s["level"] - last["level"]
        if days < OIL_CHECK_MIN_DAYS or fox < OIL_CHECK_MIN_LITRES:
            continue
        burner_h = (last["bmin"] - s["bmin"]) / 60
        coverage = 1 - (last["off"] - s["off"]) / (days * 1440)
        res = {"from": s["at"], "to": last["at"], "days": round(days, 1), "fox": round(fox, 1),
               "burner_h": round(burner_h, 1), "coverage": round(coverage, 3)}
        if coverage < 0.95 or burner_h <= 0:
            return {**res, "state": "gaps"}
        burner_l = burner_h * lph
        factor = fox / burner_l
        ok = OIL_CHECK_BAND[0] <= factor <= OIL_CHECK_BAND[1]
        return {**res, "burner": round(burner_l, 1), "factor": round(factor, 3),
                "state": "ok" if ok else "mismatch", "lph": round(lph * factor, 3) if ok else None}
    return {"state": "learning", "days": round((t1 - datetime.fromisoformat(snaps[0]["at"])).total_seconds() / 86400, 1),
            "fox": round(snaps[0]["level"] - last["level"], 1)}


# ---------------------------------------------------------------- burner minutes at a past moment
# The tank gauge (Oilfox) measures once a day at a fixed time of day, not at midnight,
# and the value reaches HA later. To compare exactly the same period, the burner counters
# are kept as a change log: [epoch minute, burner total, offline total, burner on, offline]
# (the totals are the values at the start of that minute, the flags hold until the next entry).
COUNTER_LOG_DAYS = 6


def counter_log_add(log: list, minute: int, burner_total: int, offline_total: int, burner_on: bool, offline: bool) -> None:
    flags = [int(bool(burner_on)), int(bool(offline))]
    if log and log[-1][3:] == flags:
        return
    log.append([minute, burner_total, offline_total, *flags])
    cut = minute - COUNTER_LOG_DAYS * 1440
    while len(log) > 2 and log[1][0] <= cut:
        del log[0]


def counters_at(log: list, minute: int) -> tuple[int, int] | None:
    """Burner and offline minutes counted up to the given epoch minute (None: log too short)."""
    best = None
    for e in log:
        if e[0] > minute:
            break
        best = e
    if best is None:
        return None
    dt = minute - best[0]
    return best[1] + dt * best[3], best[2] + dt * best[4]


def reading_rows(snaps: list[dict], lph: float, limit: int = 10) -> list[dict]:
    """Gauge readings side by side with the burner oil of exactly the same period."""
    rows = []
    for a, b in zip(snaps, snaps[1:]):
        if a.get("bmin") is None or b.get("bmin") is None:
            continue
        hours = (datetime.fromisoformat(b["at"]) - datetime.fromisoformat(a["at"])).total_seconds() / 3600
        burner_h = (b["bmin"] - a["bmin"]) / 60
        rows.append({"from": a["at"], "to": b["at"], "hours": round(hours, 1),
                     "fox": round(a["level"] - b["level"], 1), "burner_h": round(burner_h, 2),
                     "burner": round(burner_h * lph, 1),
                     "gaps_min": max(0, b.get("off", 0) - a.get("off", 0))})
    return rows[-limit:]
