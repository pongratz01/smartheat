"""Indoor climate physics: humidity, dew point, mould risk, ventilation (no HA imports).

Mould risk follows the usual building-physics approach (DIN 4108-2): the coldest
inner wall surface is estimated with the temperature factor fRsi
    T_surface = T_out + fRsi * (T_in - T_out)
and the relative humidity at that surface is computed. From ~70 % mould can start
growing over time, from ~80 % the risk is high.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

FRSI = {"old": 0.6, "standard": 0.7, "insulated": 0.8}


def saturation_vapour_pressure(temp: float) -> float:
    """Magnus formula, hPa (over water)."""
    return 6.112 * math.exp(17.62 * temp / (243.12 + temp))


def absolute_humidity(temp: float, rh: float) -> float:
    """g/m³"""
    e = saturation_vapour_pressure(temp) * rh / 100
    return 216.7 * e / (273.15 + temp)


def dew_point(temp: float, rh: float) -> float:
    rh = max(rh, 0.1)
    g = math.log(rh / 100) + 17.62 * temp / (243.12 + temp)
    return 243.12 * g / (17.62 - g)


def rh_at_temp(temp: float, rh: float, new_temp: float) -> float:
    """Relative humidity the same air has at another temperature."""
    e = saturation_vapour_pressure(temp) * rh / 100
    return min(100.0, 100 * e / saturation_vapour_pressure(new_temp))


@dataclass
class MouldRisk:
    level: str            # "low" | "elevated" | "high"
    surface_temp: float
    surface_rh: float
    dew_point: float


def mould_risk(t_in: float, rh_in: float, t_out: float | None, insulation: str = "standard") -> MouldRisk:
    if t_out is None:
        # without outdoor temperature assume a moderately cold wall
        surface = t_in - 3.0
    else:
        f = FRSI.get(insulation, 0.7)
        surface = t_out + f * (t_in - t_out)
        surface = min(surface, t_in)
    srh = rh_at_temp(t_in, rh_in, surface)
    level = "high" if srh >= 80 else "elevated" if srh >= 70 else "low"
    return MouldRisk(level, round(surface, 1), round(srh), round(dew_point(t_in, rh_in), 1))


@dataclass
class VentilationAdvice:
    recommended: bool
    level: str            # "none" | "suggested" | "urgent" | "useless" | "little" | "harmful"
    reason: str
    minutes: int
    abs_in: float
    abs_out: float | None
    rh_after: float | None = None   # expected humidity after airing, once the room is warm again


AIR_EXCHANGE = 0.7   # share of the room air exchanged by one shock ventilation


def airing_minutes(t_out: float | None) -> int:
    """Rule of thumb for shock ventilation (Stoßlüften) by outdoor temperature."""
    if t_out is None:
        return 10
    if t_out < 0:
        return 5
    if t_out < 6:
        return 8
    if t_out < 12:
        return 12
    if t_out < 18:
        return 20
    return 30


def ventilation_advice(
    t_in: float, rh_in: float | None, t_out: float | None, rh_out: float | None,
    rh_max: float = 60.0, mould: MouldRisk | None = None, co2: float | None = None,
    co2_max: float = 1000.0,
) -> VentilationAdvice:
    if co2 is not None and co2 >= co2_max:
        minutes = airing_minutes(t_out)
        urgent = co2 >= co2_max + 400
        abs_in = absolute_humidity(t_in, rh_in) if rh_in is not None else 0.0
        abs_out = absolute_humidity(t_out, rh_out) if t_out is not None and rh_out is not None else None
        return VentilationAdvice(
            True, "urgent" if urgent else "suggested",
            f"Verbrauchte Luft ({round(co2)} ppm CO₂) – bitte {minutes} Minuten stoßlüften.", minutes, abs_in, abs_out,
        )
    if rh_in is None:
        return VentilationAdvice(False, "none", "Die Luft ist in Ordnung.", 0, 0.0, None)
    abs_in = absolute_humidity(t_in, rh_in)
    abs_out = absolute_humidity(t_out, rh_out) if t_out is not None and rh_out is not None else None
    too_humid = rh_in >= rh_max or (mould is not None and mould.level != "low")
    if not too_humid:
        return VentilationAdvice(False, "none", "Luftfeuchtigkeit ist im grünen Bereich.", 0, abs_in, abs_out)
    rh_after = None
    if abs_out is not None:
        # a good airing exchanges roughly 70 % of the air; what is left once the room is warm again:
        rh_after = round(rh_from_abs(t_in, abs_in - AIR_EXCHANGE * (abs_in - abs_out)), 1)
        # warm, humid outside air on cool walls (cellar, workshop in summer) -> water on the walls
        if mould is not None and t_out is not None and rh_out is not None and t_out > mould.surface_temp \
                and dew_point(t_out, rh_out) >= mould.surface_temp - 0.5:
            return VentilationAdvice(
                False, "harmful",
                f"Draußen ist es warm und feucht (Taupunkt {dew_point(t_out, rh_out):.0f} °C) – die Luft würde an den kühlen "
                f"Wänden ({mould.surface_temp:.0f} °C) kondensieren. Fenster besser zu lassen, lieber am kühlen Morgen lüften.",
                0, abs_in, abs_out, rh_after)
        if abs_out >= abs_in - 0.5:
            return VentilationAdvice(
                False, "useless",
                f"Draußen ist gerade mehr Wasser in der Luft ({abs_out:.1f} g/m³) als drinnen ({abs_in:.1f} g/m³) – ".replace(".", ",")
                + "Lüften würde nicht trocknen. Das ändert sich meist, wenn es draußen kühler wird.",
                0, abs_in, abs_out, rh_after)
        if rh_after > rh_max - 2:
            return VentilationAdvice(
                False, "little",
                f"Lüften bringt gerade wenig: Danach wären es immer noch etwa {round(rh_after)} %. "
                "Besser lüften, wenn es draußen kühler oder trockener ist.",
                0, abs_in, abs_out, rh_after)
    urgent = rh_in >= rh_max + 10 or (mould is not None and mould.level == "high")
    minutes = airing_minutes(t_out)
    reason = (
        f"Luftfeuchtigkeit {round(rh_in)} % – bitte {minutes} Minuten stoßlüften."
        if not (mould and mould.level != "low")
        else f"Schimmelgefahr an kalten Wänden – bitte {minutes} Minuten stoßlüften."
    )
    if rh_after is not None:
        reason = reason + f" Danach etwa {round(rh_after)} %."
    return VentilationAdvice(True, "urgent" if urgent else "suggested", reason, minutes, abs_in, abs_out, rh_after)


def comfort_word(rh: float | None) -> str | None:
    if rh is None:
        return None
    if rh < 35:
        return "trocken"
    if rh <= 60:
        return "angenehm"
    if rh <= 70:
        return "feucht"
    return "sehr feucht"


def rh_from_abs(temp: float, abs_g: float) -> float:
    """Relative humidity (%) that ``abs_g`` g/m³ water vapour gives at ``temp``."""
    sat = absolute_humidity(temp, 100.0)
    return max(0.0, min(100.0, abs_g / sat * 100.0)) if sat else 100.0


@dataclass
class AiringCheck:
    result: str | None     # None (keep airing) | "done" | "cold" | "max"
    rh_after: float | None  # humidity to expect once the room is warm again
    minutes: float


def airing_check(
    t_start: float, minutes: float, planned: int, t_now: float | None, rh_now: float | None,
    rh_max: float, co2_now: float | None = None, co2_max: float = 1000.0, max_drop: float = 3.0,
) -> AiringCheck:
    """While a window is open: has the air really been exchanged?

    * done – the humidity the room will have once it is warm again is fine
             (≤ limit − 5 %) and CO₂ is low again; at least 3 minutes.
    * cold – the room has cooled down by ``max_drop`` K: close before the walls cool.
    * max  – twice the planned time: longer airing does not help any more.
    Measured on the room sensor, so it works whatever the weather and window size.
    """
    rh_after = None
    if t_now is not None and rh_now is not None:
        rh_after = round(rh_from_abs(t_start, absolute_humidity(t_now, rh_now)), 1)
    if minutes < 3 or t_now is None:
        return AiringCheck(None, rh_after, minutes)
    dry_ok = rh_after is None or rh_after <= rh_max - 5
    co2_ok = co2_now is None or co2_now <= co2_max - 200
    if dry_ok and co2_ok and (rh_after is not None or co2_now is not None or minutes >= planned):
        return AiringCheck("done", rh_after, minutes)
    if t_start - t_now >= max_drop:
        return AiringCheck("cold", rh_after, minutes)
    if minutes >= planned * 2:
        return AiringCheck("max", rh_after, minutes)
    return AiringCheck(None, rh_after, minutes)
