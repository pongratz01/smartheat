"""Hot water / buffer storage with a top and a bottom temperature sensor (no HA imports)."""
from __future__ import annotations

from collections import deque
from datetime import datetime, timedelta

WH_PER_LITRE_KELVIN = 1.163   # specific heat of water
COLD_WATER = 10.0             # °C reference: energy above cold mains water


def mean_temp(top: float | None, bottom: float | None) -> float | None:
    vals = [v for v in (top, bottom) if v is not None]
    return sum(vals) / len(vals) if vals else None


def stored_kwh(volume_l: float, top: float | None, bottom: float | None, cold: float = COLD_WATER) -> float | None:
    """Usable heat in the tank above cold water temperature (simple two-layer model)."""
    m = mean_temp(top, bottom)
    if m is None or volume_l <= 0:
        return None
    return max(0.0, volume_l * WH_PER_LITRE_KELVIN * (m - cold) / 1000)


class ChargeDetector:
    """Detects that something other than the heating rod heats the tank (e.g. the oil boiler).

    The tank mean temperature has to rise by at least ``rise_k`` within ``window`` while
    the rod is off.
    """

    def __init__(self, rise_k: float = 2.0, window: timedelta = timedelta(minutes=20)) -> None:
        self.rise_k = rise_k
        self.window = window
        self.samples: deque = deque(maxlen=120)
        self.charging = False

    def add(self, now: datetime, mean: float | None, rod_on: bool) -> bool:
        if mean is None:
            return self.charging
        self.samples.append((now, mean, rod_on))
        while self.samples and now - self.samples[0][0] > self.window:
            self.samples.popleft()
        if any(s[2] for s in self.samples) or len(self.samples) < 3:
            self.charging = False
            return False
        lowest = min(s[1] for s in self.samples)
        if mean - lowest >= self.rise_k:
            self.charging = True
        elif self.charging and len(self.samples) >= 3 and mean <= self.samples[-3][1]:
            self.charging = False   # no longer rising
        return self.charging


def legionella_due(last_hot: datetime | None, now: datetime, interval_days: float = 7) -> bool:
    return last_hot is None or now - last_hot >= timedelta(days=interval_days)
