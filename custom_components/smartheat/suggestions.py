"""Heating time suggestions learned from when people actually come home."""
from __future__ import annotations

import logging
from datetime import datetime, timedelta
from statistics import median

from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from .schedule import DAYS, fmt_hm, normalize_day

_LOGGER = logging.getLogger(__name__)


def arrivals_by_weekday(transitions: list[tuple[datetime, bool]], min_empty_minutes: int = 120) -> dict[int, list[int]]:
    """``transitions``: sorted (time, anybody_home) changes. Returns weekday -> arrival minutes.

    Only the first arrival in the afternoon/evening (12–22 h) after the house was
    empty for at least ``min_empty_minutes`` counts.
    """
    out: dict[int, list[int]] = {}
    seen_days: set = set()
    empty_since: datetime | None = None
    for t, home in transitions:
        if not home:
            empty_since = t
            continue
        if empty_since is None:
            continue
        minutes = t.hour * 60 + t.minute
        if (t - empty_since) >= timedelta(minutes=min_empty_minutes) and 12 * 60 <= minutes <= 22 * 60 and t.date() not in seen_days:
            seen_days.add(t.date())
            out.setdefault(t.weekday(), []).append(minutes)
        empty_since = None
    return out


def afternoon_start(day_points: list[dict]) -> tuple[int, float] | None:
    """First switch point from 12:00 that raises the temperature: (minute, temp)."""
    pts = normalize_day(day_points)
    for i in range(1, len(pts)):
        if pts[i][0] >= 12 * 60 and pts[i][1] > pts[i - 1][1]:
            return pts[i]
    return None


def suggest(schedule: dict, arrivals: dict[int, list[int]], min_samples: int = 2) -> list[dict]:
    out = []
    for wd, mins in sorted(arrivals.items()):
        if len(mins) < min_samples:
            continue
        arrive = int(median(mins))
        start = afternoon_start(schedule.get(DAYS[wd], []))
        if start is None:
            continue
        cur = start[0]
        new = None
        if cur < arrive - 90:
            new = (arrive - 45) // 15 * 15
            reason = f"Meist kommt erst gegen {fmt_hm(arrive)} Uhr jemand heim – Heizbeginn später spart Öl."
        elif cur > arrive + 30:
            new = (arrive - 30) // 15 * 15
            reason = f"Meist kommt schon gegen {fmt_hm(arrive)} Uhr jemand heim – dann ist es noch kühl."
        if new is not None and abs(new - cur) >= 30:
            out.append({"day": DAYS[wd], "current": fmt_hm(cur), "suggested": fmt_hm(new),
                        "arrival": fmt_hm(arrive), "samples": len(mins), "reason": reason})
    return out


def apply(schedule: dict, day: str, current: str, suggested: str) -> dict:
    """Move the switch point ``current`` to ``suggested`` on ``day``."""
    pts = [dict(p) for p in schedule.get(day, [])]
    for p in pts:
        if p["start"] == current:
            p["start"] = suggested
    new = dict(schedule)
    new[day] = [{"start": fmt_hm(m), "temp": t} for m, t in normalize_day(pts)]
    return new


async def async_presence_transitions(hass: HomeAssistant, persons: list[str], days: int = 28) -> list[tuple[datetime, bool]]:
    """(time, anybody home) changes of the last ``days`` days from the recorder."""
    try:
        from homeassistant.components.recorder import get_instance, history  # noqa: PLC0415
    except ImportError:
        return []
    if not persons:
        return []
    end = dt_util.utcnow()
    start = end - timedelta(days=days)

    def _load():
        changes = []
        for p in persons:
            res = history.state_changes_during_period(hass, start, end, p, no_attributes=True, include_start_time_state=True)
            for st in res.get(p, []):
                changes.append((st.last_changed, p, st.state == "home"))
        return changes

    try:
        raw = await get_instance(hass).async_add_executor_job(_load)
    except Exception as err:  # noqa: BLE001 - recorder not available
        _LOGGER.debug("SmartHeat: Anwesenheitsverlauf nicht lesbar: %s", err)
        return []
    raw.sort(key=lambda x: x[0])
    home: dict[str, bool] = {}
    out: list[tuple[datetime, bool]] = []
    last = None
    for t, p, is_home in raw:
        home[p] = is_home
        anybody = any(home.values())
        if anybody != last:
            out.append((dt_util.as_local(t), anybody))
            last = anybody
    return out
