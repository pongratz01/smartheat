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


def estimate_return(name: str, track: Track, now: datetime, near_km: float,
                    home_km: float = 0.2) -> ReturnEstimate | None:
    """Return an estimate if the person is really heading home, else None.

    GPS positions jump around, so a few hundred metres up and down must not
    count as "on the way home": the person has to be outside the home zone,
    move towards home at travel speed and have come at least 0.5 km closer.
    """
    if not track.samples:
        return None
    dist = track.samples[-1][1]
    if dist <= home_km:
        return None                          # at home – the tracker just says otherwise
    speed = track.approach_speed(now)
    if speed is None or approach_km(track) < 0.5:
        return None
    if speed >= 4:                           # faster than walking slowly, towards home
        return ReturnEstimate(name, dist, speed, dist / speed * 60)
    if dist <= near_km and speed > 1:
        return ReturnEstimate(name, dist, speed, None)
    return None


def at_home_by_gps(dist_km: float, accuracy_m: float | None, radius_m: float) -> bool:
    """Position inside the home zone (allowing for the GPS accuracy)."""
    acc = min(float(accuracy_m or 0), 150.0)
    return dist_km * 1000 <= radius_m + acc
