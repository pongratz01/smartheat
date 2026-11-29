"""Convert SmartHeat schedules into on-device backup schedules (no HA imports).

* Sonoff TRVZB (Zigbee2MQTT): per weekday up to 6 transitions "HH:mm/temp",
  the first one at 00:00, 4–35 °C in 0.5 °C steps. Used in system_mode "auto".
* Aqara E1 SRTS-A01 (Zigbee2MQTT): one profile for a set of weekdays with exactly
  4 events "H:MM,temp", events at least 60 minutes apart, total span < 24 h,
  5–30 °C. The profile repeats daily, so it is treated as cyclic.

Device limits are smaller than what SmartHeat allows, so profiles are reduced by
repeatedly merging the shortest segment into its most similar neighbour.
"""
from __future__ import annotations

from collections import Counter

from .schedule import DAYS, MINUTES_PER_DAY, effective_day, fmt_hm

SONOFF_DAY_NAMES = {
    "mon": "monday", "tue": "tuesday", "wed": "wednesday", "thu": "thursday",
    "fri": "friday", "sat": "saturday", "sun": "sunday",
}


def _round_half(temp: float, lo: float, hi: float) -> float:
    return min(hi, max(lo, round(temp * 2) / 2))


def _fmt_temp(temp: float) -> str:
    return str(int(temp)) if float(temp).is_integer() else f"{temp:.1f}"


def _segments(points: list[tuple[int, float]]) -> list[list]:
    """Switch points -> [[start, length, temp], ...] covering one day."""
    segs = []
    for i, (start, temp) in enumerate(points):
        end = points[i + 1][0] if i + 1 < len(points) else MINUTES_PER_DAY
        segs.append([start, end - start, temp])
    return segs


def _coalesce(segs: list[list], cyclic: bool) -> list[list]:
    out: list[list] = []
    for seg in segs:
        if out and out[-1][2] == seg[2]:
            out[-1][1] += seg[1]
        else:
            out.append(list(seg))
    if cyclic and len(out) > 1 and out[0][2] == out[-1][2]:
        last = out.pop()
        out[0][0] = last[0]
        out[0][1] += last[1]
    return out


def reduce_segments(segs: list[list], max_count: int, min_len: int, cyclic: bool) -> tuple[list[list], bool]:
    """Merge segments until the device limits hold. Returns (segments, changed)."""
    segs = _coalesce([list(s) for s in segs], cyclic)
    changed = False
    while len(segs) > 1 and (len(segs) > max_count or min(s[1] for s in segs) < min_len):
        idx = min(range(len(segs)), key=lambda i: segs[i][1])
        n = len(segs)
        prev_i = (idx - 1) % n if (cyclic or idx > 0) else None
        next_i = (idx + 1) % n if (cyclic or idx < n - 1) else None
        candidates = [i for i in (prev_i, next_i) if i is not None and i != idx]
        target = min(candidates, key=lambda i: (abs(segs[i][2] - segs[idx][2]), -segs[i][1]))
        seg = segs[idx]
        if target == prev_i:
            segs[target][1] += seg[1]
        else:
            segs[target][0] = seg[0]
            segs[target][1] += seg[1]
        del segs[idx]
        segs = _coalesce(segs, cyclic)
        changed = True
    if not cyclic and segs:
        segs[0][0] = 0
    return segs, changed


def to_sonoff_trvzb(schedule: dict, night: dict | None) -> tuple[dict, list[str]]:
    """Return the Z2M payload and warnings.

    Current Zigbee2MQTT expects one key per day at the top level:
    {"weekly_schedule_monday": "00:00/17 06:00/21", ...}. Older versions used a
    composite {"weekly_schedule": {"monday": ...}} – see ``sonoff_legacy_payload``.
    """
    week = {}
    warnings = []
    for i, day in enumerate(DAYS):
        pts = [(m, _round_half(t, 4, 35)) for m, t in effective_day(schedule, night, i)]
        segs, changed = reduce_segments(_segments(pts), max_count=6, min_len=10, cyclic=False)
        if changed:
            warnings.append(f"{day}: auf {len(segs)} Schaltpunkte vereinfacht (Gerätelimit 6)")
        week[f"weekly_schedule_{SONOFF_DAY_NAMES[day]}"] = " ".join(
            f"{fmt_hm(s[0])}/{_fmt_temp(s[2])}" for s in segs
        )
    return week, warnings


def sonoff_legacy_payload(payload: dict) -> dict:
    """Same schedule in the format of older Zigbee2MQTT versions."""
    return {"weekly_schedule": {k.removeprefix("weekly_schedule_"): v for k, v in payload.items()}}


def _norm_sonoff(value: str) -> list[tuple[int, float]]:
    out = []
    for part in str(value).split():
        hm, temp = part.split("/")
        h, m = hm.split(":")
        out.append((int(h) * 60 + int(m), float(temp)))
    return sorted(out)


def _norm_aqara(value: str) -> tuple:
    days, *events = str(value).split("|")
    evs = []
    for ev in events:
        hm, temp = ev.split(",")
        h, m = hm.split(":")
        evs.append((int(h) * 60 + int(m), float(temp)))
    return tuple(sorted(days.split(","))), tuple(evs)


def payload_confirmed(kind: str, payload: dict, state: dict) -> bool | None:
    """Compare what we sent with a Zigbee2MQTT state message.

    True = all values confirmed, False = a value differs, None = not in message.
    """
    try:
        if kind == "aqara_e1":
            if "schedule_settings" not in state:
                return None
            return _norm_aqara(state["schedule_settings"]) == _norm_aqara(payload["schedule_settings"])
        seen = [k for k in payload if k in state]
        if not seen:
            return None
        if len(seen) < len(payload):
            return None
        return all(_norm_sonoff(state[k]) == _norm_sonoff(payload[k]) for k in payload)
    except (ValueError, AttributeError, TypeError):
        return False


def to_aqara_e1(schedule: dict, night: dict | None) -> tuple[dict, list[str]]:
    """Return the Z2M payloads for the Aqara E1 and warnings.

    The E1 holds one daily profile. The most common weekday profile is used for
    all seven days; differing days are reported as warnings.
    """
    warnings = []
    profiles = {
        day: tuple((m, _round_half(t, 5, 30)) for m, t in effective_day(schedule, night, i))
        for i, day in enumerate(DAYS)
    }
    common, _ = Counter(profiles.values()).most_common(1)[0]
    differing = [d for d, p in profiles.items() if p != common]
    if differing:
        warnings.append(
            "Aqara E1 speichert nur ein Tagesprofil. Abweichende Tage im Backup: "
            + ", ".join(differing)
        )

    segs, changed = reduce_segments(_segments(list(common)), max_count=4, min_len=60, cyclic=True)
    if changed:
        warnings.append("Profil auf 4 Schaltpunkte mit je mindestens 1 h vereinfacht (Gerätelimit)")

    # Exactly 4 events are required: split the longest segments if needed.
    while len(segs) < 4:
        longest = max(range(len(segs)), key=lambda i: segs[i][1])
        start, length, temp = segs[longest]
        half = (length // 2) // 60 * 60 or 60
        segs[longest] = [start, half, temp]
        segs.insert(longest + 1, [(start + half) % MINUTES_PER_DAY, length - half, temp])

    segs.sort(key=lambda s: s[0] % MINUTES_PER_DAY)
    events = "|".join(f"{fmt_hm(s[0], leading_zero=False)},{s[2]:.1f}" for s in segs)
    value = f"{','.join(DAYS)}|{events}"
    return {"schedule_settings": value, "schedule": True}, warnings


def device_schedule_temps(kind: str, payload: dict, weekday: int, minute: int, window: int = 15) -> set[float]:
    """Temperatures the device's own backup schedule may set around this time.

    The value in force now, plus the one before/after a switch point that lies
    within ``window`` minutes (device clocks drift, reports arrive late).
    weekday: 0 = Monday. Used to tell a schedule switch on the device from a
    person turning the knob.
    """
    def points_for(day: int) -> list[tuple[int, float]]:
        if kind == "sonoff_trvzb":
            key = f"weekly_schedule_{SONOFF_DAY_NAMES[DAYS[day % 7]]}"
            return _norm_sonoff(payload.get(key, "")) if payload.get(key) else []
        value = payload.get("schedule_settings")
        return list(_norm_aqara(value)[1]) if value else []

    # timeline from yesterday to tomorrow, minutes relative to today 00:00
    line: list[tuple[int, float]] = []
    for offset in (-1, 0, 1):
        line += [(m + offset * MINUTES_PER_DAY, t) for m, t in points_for(weekday + offset)]
    line.sort()
    if not line:
        return set()

    def temp_at(t: int) -> float:
        cur = line[0][1]
        for m, temp in line:
            if m <= t:
                cur = temp
            else:
                break
        return cur

    return {temp_at(minute - window), temp_at(minute), temp_at(minute + window)}
