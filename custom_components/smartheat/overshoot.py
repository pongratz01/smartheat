"""Learn how far a room keeps warming after the valve closes – and close it earlier.

A radiator stays hot for a while after the thermostat closes, so the room keeps
getting warmer ("Nachlauf"). SmartHeat watches every heating cycle: from the
moment the valve should close (target reached, or the early close below) it
records the highest temperature of the next 90 minutes. The rise from that
moment to the peak is learned per room. Next time the valve is closed that much
before the target, so the room ends up at the target instead of above it.

No HA imports.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

OBSERVE = timedelta(minutes=90)
DEFAULT_LEAD = 0.2          # before anything is learned
MIN_LEAD, MAX_LEAD = 0.0, 2.0
RELEASE_BELOW = 0.4         # open again this far below the close point


@dataclass
class Cycle:
    start: datetime
    target: float
    base: float             # room temperature when the valve closed
    peak: float


def learned_lead(data: dict | None) -> tuple[float, bool]:
    """(lead in K, learned?)"""
    if not data or data.get("n", 0) < 1:
        return DEFAULT_LEAD, False
    return float(data["lead"]), data.get("n", 0) >= 2


def update_lead(data: dict | None, rise: float) -> dict:
    rise = min(MAX_LEAD, max(MIN_LEAD, rise))
    if not data or data.get("n", 0) == 0:
        return {"lead": round(rise, 2), "n": 1, "last": round(rise, 2)}
    lead = 0.7 * float(data["lead"]) + 0.3 * rise
    return {"lead": round(lead, 2), "n": int(data["n"]) + 1, "last": round(rise, 2)}


def brake_wanted(cur: float, target: float, lead: float, braking: bool) -> bool:
    """Close the valve early? (with hysteresis so it does not flap)"""
    close_at = target - max(lead, 0.0)
    if braking:
        return cur > close_at - RELEASE_BELOW
    return cur >= close_at


def brake_setpoint(cur: float, target: float, step: float = 0.5, low: float = 5.0) -> float:
    """Setpoint that makes the thermostat close: clearly below the room temperature."""
    value = min(target, cur) - 1.0
    value = (value // step) * step
    return max(low, value)


def observe(cycle: Cycle | None, now: datetime, cur: float, target: float,
            closed_now: bool) -> tuple[Cycle | None, float | None]:
    """Follow one cycle. Returns (cycle, finished rise or None).

    closed_now: the valve is (or should be) closed in this minute – target reached
    or early close active. A cycle starts at the first such minute.
    """
    if cycle is None:
        if closed_now:
            return Cycle(now, target, cur, cur), None
        return None, None
    if abs(target - cycle.target) > 0.3:
        return None, None                   # plan changed – this cycle tells nothing
    cycle.peak = max(cycle.peak, cur)
    fell_back = cur <= cycle.base - 0.5      # cooled down again, the next cycle begins
    if now - cycle.start >= OBSERVE or fell_back:
        return None, cycle.peak - cycle.base
    return cycle, None
