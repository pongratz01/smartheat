"""Air conditioners (heat pumps) per floor or group of rooms – decisions (no HA imports).

An AC unit covers several rooms (e.g. one for the ground floor, one for the attic).
SmartHeat uses the average temperature of those rooms and decides each minute:

Heating season
  * pv       – solar surplus available (decided by the PV controller)
  * cheaper  – heat from the AC costs less than heat from oil right now
               (electricity price / COP at the current outdoor temperature
               versus oil price / boiler efficiency). Radiators go lower meanwhile.
  * support  – the radiators cannot keep up: the rooms are clearly below their
               target for a while (very cold outside, after the night setback,
               coming home). The AC helps until the target is nearly reached.
Outside the heating season
  * cool     – the rooms are too warm and somebody is home (or coming home)
  * cool_pv  – too warm and solar surplus: pre-cool even if nobody is home
"""
from __future__ import annotations

from dataclasses import dataclass

HEAT_MODES = ("off", "support", "cheaper")
KWH_PER_LITRE_OIL = 10.0


def cop_at(outdoor: float | None, cop7: float = 3.2) -> float:
    """Rough efficiency of an air-to-air heat pump: ~3.2 at +7 °C, less when colder."""
    if outdoor is None:
        return cop7
    return max(1.5, min(5.0, cop7 + 0.07 * (outdoor - 7.0)))


def heat_cost_oil(oil_price_l: float | None, efficiency: float = 0.85) -> float | None:
    """€ per kWh of heat from the oil boiler."""
    if not oil_price_l:
        return None
    return oil_price_l / (KWH_PER_LITRE_OIL * efficiency)


def heat_cost_ac(power_price_kwh: float | None, outdoor: float | None, cop7: float = 3.2) -> float | None:
    """€ per kWh of heat from the AC."""
    if not power_price_kwh:
        return None
    return power_price_kwh / cop_at(outdoor, cop7)


@dataclass
class UnitInputs:
    heating_season: bool
    avg_cur: float | None
    avg_target: float | None          # average heating target of the rooms (None = rooms off)
    window_open: bool
    someone_home: bool                # home or on the way home
    pv_on: bool = False               # PV controller wants this unit running
    outdoor: float | None = None
    heat_mode: str = "support"
    cheaper: bool = False             # AC heat cheaper than oil right now
    support_gap: float = 1.5
    gap_long_enough: bool = False     # the gap has lasted the minimum time
    cool_enabled: bool = False
    cool_start: float = 25.5
    cool_target: float = 24.0
    cool_pv: bool = True
    cool_allowed_now: bool = True     # e.g. not at night if switched off
    min_outdoor_heat: float = -15.0
    running: str | None = None        # what SmartHeat runs right now ("heat:support", "cool", …)
    pv_boost: float = 1.0
    heat_allowed_now: bool = True     # not at night (quiet hours for heating)
    wood_on: bool = False             # wood stove runs: its heat costs nothing, the AC stays off


@dataclass
class UnitDecision:
    mode: str | None                  # "heat" | "cool" | None (off / leave alone)
    target: float | None
    reason: str | None


def decide_unit(i: UnitInputs) -> UnitDecision:
    off = UnitDecision(None, None, None)
    if i.window_open or i.avg_cur is None:
        return off
    if i.heating_season:
        if i.avg_target is None or (i.outdoor is not None and i.outdoor < i.min_outdoor_heat) \
                or not i.heat_allowed_now or i.wood_on:
            return off
        gap = i.avg_target - i.avg_cur
        run = i.running or ""
        # only heat when the rooms really need it – start a little below, stop a little above
        if i.pv_on:
            top = i.avg_target + i.pv_boost
            if (run == "heat:pv" and i.avg_cur < top) or i.avg_cur <= top - 0.5:
                return UnitDecision("heat", round(top, 1), "pv")
        if i.heat_mode == "cheaper" and i.cheaper and i.someone_home:
            if (run == "heat:cheaper" and i.avg_cur < i.avg_target + 0.3) or gap >= 0.3:
                return UnitDecision("heat", round(i.avg_target, 1), "cheaper")
        if i.heat_mode in ("support", "cheaper"):
            running = run == "heat:support"
            if (running and gap > 0.2) or (not running and gap >= i.support_gap and i.gap_long_enough):
                return UnitDecision("heat", round(i.avg_target, 1), "support")
        return off
    # outside the heating season: cooling
    if not i.cool_enabled:
        return off
    running = (i.running or "").startswith("cool")
    hot = i.avg_cur >= i.cool_start or (running and i.avg_cur > i.cool_target - 0.5)
    if not hot:
        return off
    if i.someone_home and i.cool_allowed_now:
        return UnitDecision("cool", i.cool_target, "cool")
    if i.pv_on and i.cool_pv:
        return UnitDecision("cool", i.cool_target, "cool_pv")
    return off


# ---------------------------------------------------------------- measured power / energy
def learn_power(old: float | None, n: int, watts: float) -> tuple[float, int]:
    """Running average of the power while the AC really works (> 80 W)."""
    if old is None or n <= 0:
        return round(watts, 1), 1
    k = 1 / min(n + 1, 60)                  # plain mean at first, then a slow moving average
    return round(old + (watts - old) * k, 1), n + 1


def counter_delta(last: float | None, value: float | None) -> float | None:
    """kWh since the last reading of an always-growing counter; None when it jumped
    backwards (reset, device swap) or implausibly far (> 3 kWh in one minute)."""
    if last is None or value is None:
        return None
    d = value - last
    return d if 0 <= d <= 3 else None


def pick_kwh(counter_kwh: float, power_kwh: float, power_minutes: int) -> tuple[float, str]:
    """Which measurement to trust for one day. Some Midea devices report the energy
    counter in a wrong scale (×10/×100): with enough power readings the two must roughly agree."""
    if power_minutes >= 30 and power_kwh >= 0.1:
        if counter_kwh <= 0 or not (0.4 <= counter_kwh / power_kwh <= 2.5):
            return round(power_kwh, 3), "power"
    if counter_kwh > 0:
        return round(counter_kwh, 3), "counter"
    if power_minutes and power_kwh > 0:
        return round(power_kwh, 3), "power"
    return 0.0, "none"
