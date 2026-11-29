"""Weather outlook: oil forecast, heating season advice, rain (no HA imports).

Copyright (c) 2026 pongratz01 – all rights reserved.
"""
from __future__ import annotations

from datetime import date, datetime

# weather conditions where an open window lets water in
WET = {"rainy", "pouring", "lightning-rainy", "hail", "snowy", "snowy-rainy"}


def _date(value, tz_local) -> date | None:
    if isinstance(value, datetime):
        return tz_local(value).date()
    try:
        return tz_local(datetime.fromisoformat(str(value).replace("Z", "+00:00"))).date()
    except (TypeError, ValueError):
        return None


def aggregate_hourly(hourly: list[dict], tz_local=lambda d: d) -> list[dict]:
    """Turn an hourly forecast into daily highs/lows (for providers without a daily one)."""
    days: dict[date, list[float]] = {}
    for f in hourly:
        d = _date(f.get("datetime"), tz_local)
        t = f.get("temperature")
        if d is None or t is None:
            continue
        days.setdefault(d, []).append(float(t))
    # only days with enough hours give a sensible mean
    return [{"datetime": d.isoformat(), "temperature": max(v), "templow": min(v), "mean": sum(v) / len(v)}
            for d, v in sorted(days.items()) if len(v) >= 12]


def daily_outlook(forecast: list[dict], base: float, lph: float | None, today: date,
                  tz_local=lambda d: d, days: int = 7) -> list[dict]:
    """Per day: mean temperature, heating degree days and expected oil (if known)."""
    out = []
    for f in forecast:
        d = _date(f.get("datetime"), tz_local)
        hi = f.get("temperature")
        if d is None or hi is None or d < today:
            continue
        lo = f.get("templow")
        mean = f.get("mean")
        if mean is None:
            mean = (float(hi) + float(lo)) / 2 if lo is not None else float(hi) - 4
        hdd = max(0.0, base - float(mean))
        out.append({
            "date": d.isoformat(), "high": round(float(hi), 1),
            "low": round(float(lo), 1) if lo is not None else None,
            "mean": round(float(mean), 1), "hdd": round(hdd, 1),
            "litres": round(lph * hdd, 1) if lph else None,
            "condition": f.get("condition"),
        })
        if len(out) >= days:
            break
    return out


def season_advice(season_on: bool, outlook: list[dict], current_avg: float | None,
                  start_below: float = 12.0, stop_above: float = 16.0) -> str | None:
    """'start' / 'stop' when the heating season helper should probably be switched."""
    nxt = outlook[:3]
    if len(nxt) < 2:
        return None
    mean = sum(d["mean"] for d in nxt) / len(nxt)
    frost = any(d["low"] is not None and d["low"] <= 0 for d in nxt)
    if not season_on and (mean < start_below or frost):
        return "start"
    if season_on and mean >= stop_above and (current_avg is None or current_avg >= stop_above - 2) and not frost:
        return "stop"
    return None
