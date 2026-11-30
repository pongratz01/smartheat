"""Presence: is anybody home, is somebody coming back? (no HA imports)

Uses the GPS position of person entities (Home Assistant Companion App).
A person counts as "returning" when the distance to home has been shrinking at
travel speed and the estimated arrival is earlier than the time the house needs
to warm up – or when the person is already close and approaching.
"""
from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timedelta


def distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


@dataclass
class Track:
    samples: deque = field(default_factory=lambda: deque(maxlen=60))

    def add(self, now: datetime, dist: float) -> None:
        if self.samples and (now - self.samples[-1][0]) < timedelta(seconds=30):
            self.samples[-1] = (now, dist)
        else:
            self.samples.append((now, dist))
        while self.samples and now - self.samples[0][0] > timedelta(minutes=30):
            self.samples.popleft()

    def approach_speed(self, now: datetime) -> float | None:
        """km/h towards home over the last 3–30 minutes (positive = approaching)."""
        if len(self.samples) < 2:
            return None
        t_now, d_now = self.samples[-1]
        for t, d in self.samples:
            minutes = (t_now - t).total_seconds() / 60
            if minutes >= 3:
                return (d - d_now) / (minutes / 60)
        return None


@dataclass
class ReturnEstimate:
    name: str
    distance: float
    speed: float | None
    eta_minutes: float | None


def approach_km(track: Track) -> float:
    """How much closer the person got over the tracked period (km)."""
    if len(track.samples) < 2:
        return 0.0
    return track.samples[0][1] - track.samples[-1][1]


def steady_approach(track: Track, now: datetime, minutes: float = 10.0, min_km: float = 2.0) -> bool:
    """Coming closer the whole time for at least ``minutes`` (and 2 km) – not just a detour
    of someone driving around nearby (e.g. a delivery round)."""
    recent = [(t, d) for t, d in track.samples if now - t <= timedelta(minutes=20)]
    if len(recent) < 2 or (recent[-1][0] - recent[0][0]) < timedelta(minutes=minutes):
        return False
    if recent[0][1] - recent[-1][1] < min_km:
        return False
    best = recent[0][1]
    for _, d in recent[1:]:
        if d > best + 0.2:                   # went away from home again in between
            return False
        best = min(best, d)
    return True


def estimate_return(name: str, track: Track, now: datetime, near_km: float,
                    home_km: float = 0.2, predict: bool = True) -> ReturnEstimate | None:
    """Return an estimate if the person is really heading home, else None.

    * near: within ``near_km`` of home and coming closer (≥ 0.5 km) – always.
    * predict: further away only if the person has been approaching steadily for
      10+ minutes at travel speed; the caller then checks the arrival time against
      the warm-up time. Can be switched off per person (people who drive around
      nearby for work would otherwise trigger it again and again).
    GPS positions jump around, so a few hundred metres never count.
    """
    if not track.samples:
        return None
    dist = track.samples[-1][1]
    if dist <= home_km:
        return None                          # at home – the tracker just says otherwise
    speed = track.approach_speed(now)
    if speed is None or approach_km(track) < 0.5:
        return None
    if dist <= near_km and speed > 1:
        return ReturnEstimate(name, dist, speed, None)
    if predict and speed >= 15 and steady_approach(track, now):
        return ReturnEstimate(name, dist, speed, dist / speed * 60)
    return None


def at_home_by_gps(dist_km: float, accuracy_m: float | None, radius_m: float) -> bool:
    """Position inside the home zone (allowing for the GPS accuracy)."""
    acc = min(float(accuracy_m or 0), 150.0)
    return dist_km * 1000 <= radius_m + acc
