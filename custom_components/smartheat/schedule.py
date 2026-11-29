"""Pure schedule logic for SmartHeat (no Home Assistant imports).

A room schedule is a dict ``{"mon": [{"start": "00:00", "temp": 17.0}, ...], ...}``.
Each day is a list of switch points; the temperature of a switch point is valid
until the next one. Night setback is an optional overlay that caps the scheduled
temperature in a (possibly midnight-crossing) time window.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
MINUTES_PER_DAY = 1440

DEFAULT_DAY = [
    {"start": "00:00", "temp": 17.0},
    {"start": "06:00", "temp": 21.0},
    {"start": "22:00", "temp": 17.0},
]


def default_schedule() -> dict:
    return {d: [dict(p) for p in DEFAULT_DAY] for d in DAYS}


def parse_hm(value: str) -> int:
    """'06:30' -> 390. '24:00' is allowed and means end of day."""
    hours, minutes = value.strip().split(":")
    h, m = int(hours), int(minutes)
    if not (0 <= h <= 24 and 0 <= m < 60) or (h == 24 and m):
        raise ValueError(f"Ungültige Uhrzeit: {value}")
    return h * 60 + m


def fmt_hm(minute: int, leading_zero: bool = True) -> str:
    h, m = divmod(int(minute) % MINUTES_PER_DAY, 60)
    return f"{h:02d}:{m:02d}" if leading_zero else f"{h}:{m:02d}"


def normalize_day(points: list[dict]) -> list[tuple[int, float]]:
    """Sort, de-duplicate and ensure a switch point at 00:00."""
    parsed = sorted(
        ((parse_hm(p["start"]), float(p["temp"])) for p in points or []),
        key=lambda x: x[0],
    )
    parsed = [p for p in parsed if p[0] < MINUTES_PER_DAY]
    if not parsed:
        return [(0, 17.0)]
    # Later duplicates win
    dedup: dict[int, float] = {}
    for minute, temp in parsed:
        dedup[minute] = temp
    result = sorted(dedup.items())
    if result[0][0] != 0:
        result.insert(0, (0, result[0][1]))
    return result


def validate_schedule(schedule: dict) -> dict:
    """Return a cleaned schedule or raise ValueError."""
    clean = {}
    for day in DAYS:
        pts = normalize_day(schedule.get(day, DEFAULT_DAY))
        for _, temp in pts:
            if not 4.0 <= temp <= 35.0:
                raise ValueError(f"Temperatur {temp} °C außerhalb 4–35 °C ({day})")
        clean[day] = [{"start": fmt_hm(m), "temp": t} for m, t in pts]
    return clean


def night_active(night: dict | None, minute: int) -> bool:
    if not night or not night.get("enabled"):
        return False
    start, end = parse_hm(night["start"]), parse_hm(night["end"])
    if start == end:
        return False
    if start < end:
        return start <= minute < end
    return minute >= start or minute < end


def day_values(schedule: dict, night: dict | None, day_index: int) -> list[float]:
    """Effective temperature for every minute of the given weekday (0 = Monday)."""
    pts = normalize_day(schedule.get(DAYS[day_index % 7], DEFAULT_DAY))
    values = [0.0] * MINUTES_PER_DAY
    for i, (start, temp) in enumerate(pts):
        end = pts[i + 1][0] if i + 1 < len(pts) else MINUTES_PER_DAY
        for m in range(start, end):
            values[m] = temp
    if night and night.get("enabled"):
        ntemp = float(night["temp"])
        for m in range(MINUTES_PER_DAY):
            if night_active(night, m) and ntemp < values[m]:
                values[m] = ntemp
    return values


def compress(values: list[float]) -> list[tuple[int, float]]:
    """Minute values -> switch points [(start_minute, temp), ...]."""
    out: list[tuple[int, float]] = []
    for minute, temp in enumerate(values):
        if not out or out[-1][1] != temp:
            out.append((minute, temp))
    return out


def effective_day(schedule: dict, night: dict | None, day_index: int) -> list[tuple[int, float]]:
    return compress(day_values(schedule, night, day_index))


@dataclass
class ScheduledState:
    temp: float
    base_temp: float
    night: bool
    next_change: datetime | None
    next_temp: float | None


def scheduled_state(
    schedule: dict, night: dict | None, now: datetime, remap: dict | None = None
) -> ScheduledState:
    """Scheduled temperature at ``now`` and the next point where it changes.

    ``remap`` maps dates to the weekday profile to use instead (0 = Monday),
    e.g. a public holiday on a Tuesday is heated like a Sunday.
    """
    remap = remap or {}
    minute = now.hour * 60 + now.minute
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)

    def idx(offset: int) -> int:
        d = (midnight + timedelta(days=offset)).date()
        return remap.get(d, d.weekday())

    day = idx(0)
    base = day_values(schedule, None, day)[minute]
    today = day_values(schedule, night, day)
    current = today[minute]

    for offset in range(0, 8):
        values = today if offset == 0 else day_values(schedule, night, idx(offset))
        start = minute + 1 if offset == 0 else 0
        for m in range(start, MINUTES_PER_DAY):
            if values[m] != current:
                return ScheduledState(
                    temp=current,
                    base_temp=base,
                    night=current < base,
                    next_change=midnight + timedelta(days=offset, minutes=m),
                    next_temp=values[m],
                )
    return ScheduledState(current, base, current < base, None, None)
