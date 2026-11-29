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
    level: str            # "none" | "suggested" | "urgent" | "useless"
    reason: str
    minutes: int
    abs_in: float
    abs_out: float | None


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
    if abs_out is not None and abs_out >= abs_in - 0.5:
        return VentilationAdvice(
            False, "useless",
            "Draußen ist die Luft gerade feuchter – Lüften würde nicht trocknen.", 0, abs_in, abs_out,
        )
    urgent = rh_in >= rh_max + 10 or (mould is not None and mould.level == "high")
    minutes = airing_minutes(t_out)
    reason = (
        f"Luftfeuchtigkeit {round(rh_in)} % – bitte {minutes} Minuten stoßlüften."
        if not (mould and mould.level != "low")
        else f"Schimmelgefahr an kalten Wänden – bitte {minutes} Minuten stoßlüften."
    )
    return VentilationAdvice(True, "urgent" if urgent else "suggested", reason, minutes, abs_in, abs_out)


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
