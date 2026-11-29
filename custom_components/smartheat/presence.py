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


def estimate_return(name: str, track: Track, now: datetime, near_km: float) -> ReturnEstimate | None:
    """Return an estimate if the person is heading home, else None."""
    if not track.samples:
        return None
    dist = track.samples[-1][1]
    speed = track.approach_speed(now)
    if speed is not None and speed >= 4:     # faster than walking slowly, towards home
        return ReturnEstimate(name, dist, speed, dist / speed * 60)
    if dist <= near_km and (speed is None or speed > 0.5):
        return ReturnEstimate(name, dist, speed, None)
    return None
