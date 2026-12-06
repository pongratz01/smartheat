"""Decision engine: which target a room should get right now (no HA imports).

Priority (highest first):
  1. room disabled             -> SmartHeat does not touch the thermostats
  2. room switched off         -> frost protection
  2a. valve exercise           -> fully open for a few minutes (outside the heating season)
  2b. heating season off       -> off (manual override still possible), windows are ignored
  3. window open (after delay) -> off / frost protection
  4. manual override           -> override temperature until it expires
  5. vacation                  -> vacation temperature, pre-heated for the return
  6. warm outside (summer)     -> off
  7. nobody at home            -> away temperature (never above the schedule)
  8. pre-heating               -> next comfort temperature ahead of time
  9. schedule incl. night setback (+ cold weather compensation)
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta

from .schedule import ScheduledState

REASON_DISABLED = "disabled"
REASON_ROOM_OFF = "room_off"
REASON_WINDOW = "window"
REASON_OVERRIDE = "override"
REASON_EXERCISE = "exercise"
REASON_SEASON = "season_off"
REASON_VACATION = "vacation"
REASON_SUMMER = "summer"
REASON_AWAY = "away"
REASON_PREHEAT = "preheat"
REASON_PV = "pv"
REASON_AC = "ac"            # the AC heats (cheaper than oil) -> radiators lower
REASON_NIGHT = "night"
REASON_SCHEDULE = "schedule"
REASONS = [
    REASON_DISABLED, REASON_ROOM_OFF, REASON_EXERCISE, REASON_SEASON, REASON_WINDOW, REASON_OVERRIDE,
    REASON_VACATION, REASON_SUMMER, REASON_AWAY, REASON_PREHEAT, REASON_PV, REASON_AC, REASON_NIGHT, REASON_SCHEDULE,
]


@dataclass
class RoomInputs:
    enabled: bool
    room_mode: str  # "auto" | "off"
    window_open: bool
    window_action: str  # "off" | "frost"
    frost_temp: float
    scheduled: ScheduledState
    override_temp: float | None = None
    override_until: datetime | None = None
    summer: bool = False
    cold_boost: float = 0.0
    current_temp: float | None = None
    heat_rate: float | None = None          # °C per hour, learned
    preheat_max_minutes: float = 0.0        # 0 = pre-heating disabled
    vacation_until: datetime | None = None
    vacation_temp: float = 15.0
    vacation_return_temp: float | None = None  # schedule temperature when the vacation ends
    away: bool = False
    away_temp: float = 17.0
    season_off: bool = False
    exercise: bool = False
    bleed: bool = False               # bleeding: open fully even if the room is switched off
    exercise_temp: float = 30.0
    pv_reduce: float = 0.0          # AC heats (solar power or cheaper) -> radiators lower
    pv_reduce_reason: str = "pv"    # "pv" = solar power, "ac" = AC cheaper than oil
    sun_reduce: float = 0.0         # sunny room on a sunny day -> slightly lower during the day
    extra: dict = field(default_factory=dict)


@dataclass
class Decision:
    control: bool
    hvac: str  # "heat" | "off"
    temp: float | None
    reason: str
    until: datetime | None = None
    boost: float = 0.0
    preheat_minutes: float | None = None


def preheat_minutes(current: float | None, target: float, rate: float | None, max_minutes: float) -> float | None:
    """Minutes needed to get from current to target (with 10 min margin)."""
    if current is None or not rate or rate <= 0 or max_minutes <= 0:
        return None
    delta = target - current
    if delta <= 0.2:
        return 0.0
    return min(max_minutes, delta / rate * 60 + 10)


def decide(inp: RoomInputs, now: datetime) -> Decision:
    if not inp.enabled:
        return Decision(False, "heat", None, REASON_DISABLED)
    if inp.bleed:
        return Decision(True, "heat", inp.exercise_temp, REASON_EXERCISE)
    if inp.room_mode == "off":
        return Decision(True, "off", inp.frost_temp, REASON_ROOM_OFF)
    if inp.exercise:
        return Decision(True, "heat", inp.exercise_temp, REASON_EXERCISE)
    override_active = inp.override_temp is not None and (inp.override_until is None or now < inp.override_until)
    if inp.season_off:
        if override_active:
            return Decision(True, "heat", inp.override_temp, REASON_OVERRIDE, inp.override_until)
        return Decision(True, "off", inp.frost_temp, REASON_SEASON)
    if inp.window_open:
        if inp.window_action == "frost":
            return Decision(True, "heat", inp.frost_temp, REASON_WINDOW)
        return Decision(True, "off", inp.frost_temp, REASON_WINDOW)
    if inp.override_temp is not None and (inp.override_until is None or now < inp.override_until):
        return Decision(True, "heat", inp.override_temp, REASON_OVERRIDE, inp.override_until)
    if inp.vacation_until is not None and now < inp.vacation_until:
        ret = inp.vacation_return_temp
        if ret is not None and ret > inp.vacation_temp and not inp.summer:
            need = preheat_minutes(inp.current_temp, ret, inp.heat_rate, max(inp.preheat_max_minutes, 360))
            if need and now >= inp.vacation_until - timedelta(minutes=need):
                return Decision(True, "heat", ret, REASON_PREHEAT, inp.vacation_until, 0.0, round(need))
        if inp.summer:
            return Decision(True, "off", inp.frost_temp, REASON_VACATION, inp.vacation_until)
        return Decision(True, "heat", inp.vacation_temp, REASON_VACATION, inp.vacation_until)
    if inp.summer:
        return Decision(True, "off", inp.frost_temp, REASON_SUMMER)

    sched = inp.scheduled
    if inp.away:
        return Decision(True, "heat", min(sched.temp, inp.away_temp), REASON_AWAY)
    boost = inp.cold_boost if not sched.night else 0.0

    # Pre-heating: the next switch point raises the temperature and we need time to get there.
    if (
        sched.next_change is not None
        and sched.next_temp is not None
        and sched.next_temp > sched.temp
        and inp.preheat_max_minutes > 0
    ):
        need = preheat_minutes(inp.current_temp, sched.next_temp + inp.cold_boost, inp.heat_rate, inp.preheat_max_minutes)
        if need and now >= sched.next_change - timedelta(minutes=need):
            return Decision(True, "heat", sched.next_temp + inp.cold_boost, REASON_PREHEAT,
                            sched.next_change, inp.cold_boost, round(need))

    reason = REASON_NIGHT if sched.night else REASON_SCHEDULE
    if not sched.night:
        boost -= inp.sun_reduce
    temp = sched.temp + boost
    if inp.pv_reduce > 0:
        why = REASON_AC if inp.pv_reduce_reason == REASON_AC else REASON_PV
        return Decision(True, "heat", max(inp.frost_temp, temp - inp.pv_reduce), why, sched.next_change, boost)
    return Decision(True, "heat", temp, reason, sched.next_change, boost)
