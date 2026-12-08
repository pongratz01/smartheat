"""Unit tests for the pure SmartHeat logic."""
from datetime import datetime

import pytest

from custom_components.smartheat.device_schedule import to_aqara_e1, to_sonoff_trvzb
from custom_components.smartheat.engine import RoomInputs, decide
from custom_components.smartheat.schedule import (
    default_schedule,
    effective_day,
    parse_hm,
    scheduled_state,
    validate_schedule,
)

NIGHT = {"enabled": True, "start": "22:30", "end": "05:30", "temp": 16.0}


def test_parse_and_validate():
    assert parse_hm("06:30") == 390
    with pytest.raises(ValueError):
        parse_hm("25:00")
    clean = validate_schedule({"mon": [{"start": "06:00", "temp": 21}]})
    assert clean["mon"][0] == {"start": "00:00", "temp": 21.0}
    with pytest.raises(ValueError):
        validate_schedule({"mon": [{"start": "00:00", "temp": 50}]})


def test_night_setback_caps_schedule():
    pts = effective_day(default_schedule(), NIGHT, 0)
    assert pts == [(0, 16.0), (330, 17.0), (360, 21.0), (1320, 17.0), (1350, 16.0)]


def test_scheduled_state_next_change():
    sched = default_schedule()
    st = scheduled_state(sched, NIGHT, datetime(2026, 11, 30, 23, 0))  # Monday
    assert st.temp == 16.0 and st.night
    assert st.next_change == datetime(2026, 12, 1, 5, 30)
    assert st.next_temp == 17.0


def test_sonoff_reduces_to_six():
    sched = default_schedule()
    sched["mon"] = [{"start": f"{h:02d}:00", "temp": 17 + ((h // 2) % 2) * 3} for h in range(0, 24, 2)]
    payload, warnings = to_sonoff_trvzb(sched, None)
    mon = payload["weekly_schedule_monday"].split()
    assert len(mon) <= 6 and mon[0].startswith("00:00/")
    assert warnings
    tue = payload["weekly_schedule_tuesday"]
    assert tue == "00:00/17 06:00/21 22:00/17"


def test_aqara_exactly_four_events():
    payload, warnings = to_aqara_e1(default_schedule(), NIGHT)
    days, *events = payload["schedule_settings"].split("|")
    assert days == "mon,tue,wed,thu,fri,sat,sun"
    assert len(events) == 4
    times = [parse_hm(e.split(",")[0]) for e in events]
    gaps = [(times[(i + 1) % 4] - times[i]) % 1440 for i in range(4)]
    assert all(g >= 60 for g in gaps) and sum(gaps) == 1440


def test_aqara_constant_profile_padded():
    sched = {d: [{"start": "00:00", "temp": 20}] for d in default_schedule()}
    payload, _ = to_aqara_e1(sched, None)
    assert len(payload["schedule_settings"].split("|")) == 5


def test_decide_priorities():
    now = datetime(2026, 11, 30, 12, 0)
    st = scheduled_state(default_schedule(), None, now)
    base = dict(enabled=True, room_mode="auto", window_open=False, window_action="off",
                frost_temp=7.0, scheduled=st)
    assert decide(RoomInputs(**base), now).temp == 21.0
    assert decide(RoomInputs(**{**base, "override_temp": 23.0}), now).reason == "override"
    d = decide(RoomInputs(**{**base, "override_temp": 23.0, "window_open": True}), now)
    assert d.reason == "window" and d.hvac == "off"
    assert not decide(RoomInputs(**{**base, "enabled": False}), now).control


def test_sonoff_confirmation_and_legacy():
    from custom_components.smartheat.device_schedule import payload_confirmed, sonoff_legacy_payload
    payload, _ = to_sonoff_trvzb(default_schedule(), None)
    assert sonoff_legacy_payload(payload)["weekly_schedule"]["monday"] == payload["weekly_schedule_monday"]
    state = {k: v.replace("/21", "/21.0") for k, v in payload.items()}
    assert payload_confirmed("sonoff_trvzb", payload, state) is True
    state["weekly_schedule_friday"] = "00:00/18"
    assert payload_confirmed("sonoff_trvzb", payload, state) is False
    assert payload_confirmed("sonoff_trvzb", payload, {"battery": 80}) is None
    aq, _ = to_aqara_e1(default_schedule(), None)
    z2m_style = aq["schedule_settings"].replace("6:00", "6:00")
    assert payload_confirmed("aqara_e1", aq, {"schedule_settings": z2m_style}) is True


def test_outdoor_influence():
    now = datetime(2026, 11, 30, 5, 30)  # Monday, 30 min before 06:00 -> 21 °C
    st = scheduled_state(default_schedule(), None, now)
    base = dict(enabled=True, room_mode="auto", window_open=False, window_action="off",
                frost_temp=7.0, scheduled=st, current_temp=19.0, heat_rate=2.0, preheat_max_minutes=120)
    d = decide(RoomInputs(**base), now)
    assert d.reason == "preheat" and d.temp == 21.0 and d.preheat_minutes == 70
    d = decide(RoomInputs(**{**base, "current_temp": 20.5}), now)
    assert d.reason == "schedule"  # only 25 min needed, not yet
    assert decide(RoomInputs(**{**base, "summer": True}), now).hvac == "off"
    d = decide(RoomInputs(**{**base, "preheat_max_minutes": 0, "cold_boost": 0.5}), now)
    assert d.temp == 17.5 and d.boost == 0.5


def test_humidity_physics():
    from custom_components.smartheat.climate_calc import (
        absolute_humidity, dew_point, mould_risk, ventilation_advice,
    )
    assert round(absolute_humidity(20, 50), 1) == 8.6
    assert round(dew_point(20, 50), 1) == 9.3
    risk = mould_risk(20, 65, -5, "old")       # surface 10 °C
    assert risk.level == "high" and risk.surface_temp == 10.0
    assert mould_risk(21, 45, 5).level == "low"
    adv = ventilation_advice(21, 68, 2, 85)
    assert adv.recommended and adv.minutes == 8
    adv = ventilation_advice(24, 62, 26, 80)   # humid summer air outside
    assert not adv.recommended and adv.level == "useless"


def test_vacation_and_away():
    from datetime import timedelta
    now = datetime(2026, 11, 30, 12, 0)
    st = scheduled_state(default_schedule(), None, now)
    base = dict(enabled=True, room_mode="auto", window_open=False, window_action="off", frost_temp=7.0,
                scheduled=st, current_temp=15.0, heat_rate=2.0, preheat_max_minutes=120)
    end = now + timedelta(days=2)
    d = decide(RoomInputs(**base, vacation_until=end, vacation_temp=15.0, vacation_return_temp=21.0), now)
    assert d.reason == "vacation" and d.temp == 15.0
    soon = end - timedelta(hours=3)   # needs 6 °C / 2 °C/h = 3 h + 10 min
    d = decide(RoomInputs(**base, vacation_until=end, vacation_temp=15.0, vacation_return_temp=21.0), soon)
    assert d.reason == "preheat" and d.temp == 21.0
    d = decide(RoomInputs(**base, away=True, away_temp=17.0), now)
    assert d.reason == "away" and d.temp == 17.0
    d = decide(RoomInputs(**{**base, "override_temp": 22.0}, away=True), now)
    assert d.reason == "override"


def test_season_exercise_and_free_day():
    from datetime import date
    now = datetime(2026, 11, 30, 12, 0)   # Monday
    st = scheduled_state(default_schedule(), None, now)
    base = dict(enabled=True, room_mode="auto", window_open=True, window_action="off", frost_temp=7.0, scheduled=st)
    d = decide(RoomInputs(**base, season_off=True), now)
    assert d.reason == "season_off" and d.hvac == "off"        # window ignored
    d = decide(RoomInputs(**{**base, "override_temp": 22.0}, season_off=True), now)
    assert d.reason == "override" and d.temp == 22.0
    d = decide(RoomInputs(**base, season_off=True, exercise=True), now)
    assert d.reason == "exercise" and d.hvac == "heat" and d.temp == 30.0
    d = decide(RoomInputs(**{**base, "room_mode": "off"}, season_off=True, bleed=True), now)
    assert d.reason == "exercise" and d.hvac == "heat"                    # bleeding opens rooms switched off too
    assert decide(RoomInputs(**{**base, "room_mode": "off"}, season_off=True, exercise=True), now).reason == "room_off"
    # Monday as a holiday -> Sunday profile
    sched = default_schedule()
    sched["sun"] = [{"start": "00:00", "temp": 17}, {"start": "08:00", "temp": 22}]
    at7 = datetime(2026, 11, 30, 7, 0)
    assert scheduled_state(sched, None, at7).temp == 21.0
    hol = scheduled_state(sched, None, at7, {date(2026, 11, 30): 6})
    assert hol.temp == 17.0 and hol.next_change == datetime(2026, 11, 30, 8, 0) and hol.next_temp == 22.0


def test_oil_ledger():
    from custom_components.smartheat.energy import process_level, reach_days
    st = {}
    vals = [3000, 2992, 2995, 2985, 2986, 4800, 4790]
    used = refill = 0.0
    for v in vals:
        u = process_level(st, v)
        used += u.consumed
        refill += u.refill
    assert used == 15 + 10 and refill == 4800 - 2985
    days = {f"2026-11-{d:02d}": {"oil": 12.0, "hdd": 12.0} for d in range(1, 15)}
    assert round(reach_days(1200, days)) == 100


def test_pv_surplus_controller():
    from datetime import timedelta
    from custom_components.smartheat.pv import Consumer, SurplusState, step
    t = datetime(2026, 5, 1, 11, 0)
    st = SurplusState()
    cons = [Consumer("rod", 3000), Consumer("ac_wz", 900)]
    on_all = []
    for i in range(4):                                  # 3500 W export for 3+ minutes -> rod on
        on, off = step(st, cons, 3500, t + timedelta(minutes=i))
        on_all += on
    assert on_all == ["rod"]
    # rod draws 3000 -> export 500, AC needs 900+200 -> stays off
    for i in range(4, 8):
        on, _ = step(st, cons, 500, t + timedelta(minutes=i))
        assert not on
    # clouds: importing 800 W -> rod off after min_on (10 min) and off delay
    offs = []
    for i in range(8, 16):
        _, off = step(st, cons, -800, t + timedelta(minutes=i))
        offs += off
    assert offs == ["rod"]
    # not allowed -> off immediately
    st2 = SurplusState(on={"ac_wz": t})
    _, off = step(st2, [Consumer("ac_wz", 900, allowed=False)], 2000, t + timedelta(minutes=1))
    assert off == ["ac_wz"]


def test_schedule_suggestions():
    from custom_components.smartheat.suggestions import apply, arrivals_by_weekday, suggest
    tr = []
    for week in range(4):     # Wednesdays: leave 07:30, back 18:10
        d = datetime(2026, 11, 4 + 7 * week)
        tr += [(d.replace(hour=7, minute=30), False), (d.replace(hour=18, minute=10), True)]
    arr = arrivals_by_weekday(tr)
    assert arr == {2: [1090] * 4}
    sched = default_schedule()
    sched["wed"] = [{"start": "00:00", "temp": 17}, {"start": "06:00", "temp": 21},
                    {"start": "08:00", "temp": 18}, {"start": "15:00", "temp": 21}, {"start": "22:00", "temp": 17}]
    sug = suggest(sched, arr)
    assert sug[0]["day"] == "wed" and sug[0]["current"] == "15:00" and sug[0]["suggested"] == "17:15"
    new = apply(sched, "wed", "15:00", "17:15")
    assert {"start": "17:15", "temp": 21.0} in new["wed"]


def test_storage_helpers():
    from datetime import timedelta
    from custom_components.smartheat.storage import ChargeDetector, legionella_due, stored_kwh
    assert round(stored_kwh(200, 60, 40), 2) == round(200 * 1.163 * 40 / 1000, 2)
    det = ChargeDetector()
    t = datetime(2026, 11, 30, 6, 0)
    vals = [40, 40.2, 41, 42, 43, 44]
    res = [det.add(t + timedelta(minutes=3 * i), v, False) for i, v in enumerate(vals)]
    assert res[-1] and not res[1]
    assert not ChargeDetector().add(t, 40, True)
    assert legionella_due(None, t) and not legionella_due(t - timedelta(days=2), t)


def test_litres_per_hdd_skips_wood_days():
    from custom_components.smartheat.energy import litres_per_hdd
    days = {"2026-11-01": {"oil": 10, "hdd": 10}, "2026-11-02": {"oil": 1, "hdd": 10, "wood_min": 300}}
    assert litres_per_hdd(days) == 1.0


def test_outlook_and_season_advice():
    from datetime import date
    from custom_components.smartheat.outlook import aggregate_hourly, daily_outlook, season_advice
    fc = [{"datetime": "2026-11-29T12:00:00", "temperature": 6, "templow": 0},
          {"datetime": "2026-11-30T12:00:00", "temperature": 4, "templow": -2},
          {"datetime": "2026-12-01T12:00:00", "temperature": 8, "templow": 2},
          {"datetime": "2026-11-28T12:00:00", "temperature": 9, "templow": 3}]
    out = daily_outlook(fc, 15.0, 1.5, date(2026, 11, 29))
    assert [d["date"] for d in out] == ["2026-11-29", "2026-11-30", "2026-12-01"]
    assert out[0]["mean"] == 3.0 and out[0]["hdd"] == 12.0 and out[0]["litres"] == 18.0
    assert season_advice(False, out, 5.0) == "start"
    assert season_advice(True, out, 5.0) is None
    warm = [{"date": "x", "mean": 18, "low": 10}, {"date": "y", "mean": 17, "low": 9}, {"date": "z", "mean": 19, "low": 11}]
    assert season_advice(True, warm, 17.0) == "stop"
    assert season_advice(True, warm, 9.0) is None          # still cold right now
    assert season_advice(False, warm, 17.0) is None
    hourly = [{"datetime": f"2026-11-29T{h:02d}:00:00", "temperature": h / 2} for h in range(24)]
    agg = aggregate_hourly(hourly + [{"datetime": "2026-11-30T00:00:00", "temperature": 1}])
    assert len(agg) == 1 and agg[0]["temperature"] == 11.5 and agg[0]["templow"] == 0


def test_overshoot_learning():
    from datetime import datetime, timedelta
    from custom_components.smartheat.overshoot import (
        brake_setpoint, brake_wanted, learned_lead, observe, update_lead)
    assert learned_lead(None) == (0.2, False)
    t0 = datetime(2026, 11, 29, 6, 0)
    cyc, rise = observe(None, t0, 20.9, 21.5, False)
    assert cyc is None and rise is None
    cyc, _ = observe(None, t0, 21.5, 21.5, True)               # target reached, valve closes
    temps = [21.6, 21.8, 22.0, 22.0, 21.9, 21.7]
    for i, t in enumerate(temps):
        cyc, rise = observe(cyc, t0 + timedelta(minutes=10 * (i + 1)), t, 21.5, False)
    cyc, rise = observe(cyc, t0 + timedelta(minutes=95), 21.6, 21.5, False)
    assert cyc is None and abs(rise - 0.5) < 1e-9
    d = update_lead(None, rise)
    assert learned_lead(d) == (0.5, False)
    d = update_lead(d, 0.3)
    assert learned_lead(d) == (0.44, True)
    # brake with hysteresis
    assert not brake_wanted(20.9, 21.5, 0.5, False)
    assert brake_wanted(21.0, 21.5, 0.5, False)
    assert brake_wanted(20.7, 21.5, 0.5, True)
    assert not brake_wanted(20.6, 21.5, 0.5, True)
    assert brake_setpoint(21.0, 21.5) == 20.0
    # plan changed -> cycle dropped
    cyc, _ = observe(None, t0, 21.5, 21.5, True)
    assert observe(cyc, t0 + timedelta(minutes=5), 21.6, 19.0, False) == (None, None)


def test_version_consistent():
    """manifest.json, panel version and the newest CHANGELOG entry must agree –
    otherwise no release is created and HACS shows a commit number."""
    import json
    import re
    from pathlib import Path
    base = Path(__file__).parent.parent / "custom_components" / "smartheat"
    manifest = json.loads((base / "manifest.json").read_text())["version"]
    ws = re.search(r'^VERSION = "(.+)"', (base / "websocket.py").read_text(), re.M).group(1)
    top = re.search(r"^## (\S+)", (base / "CHANGELOG.md").read_text(encoding="utf-8"), re.M).group(1)
    assert manifest == ws == top


def test_room_links():
    from custom_components.smartheat.links import normalize_links, target_conflicts, window_group
    links = normalize_links([
        {"a": "vorraum", "b": "kueche", "kind": "open"},
        {"a": "kueche", "b": "wohnzimmer"},                       # open by default
        {"a": "wohnzimmer", "b": "sohn", "kind": "stairs"},       # windows not shared by default
        {"a": "kueche", "b": "vorraum"},                          # duplicate
        {"a": "x", "b": "x"},
    ])
    assert len(links) == 3 and links[2]["share_windows"] is False
    assert window_group("wohnzimmer", links) == {"vorraum", "kueche"}   # front door reaches the living room
    assert window_group("sohn", links) == set()
    c = target_conflicts(links, {"kueche": 22.0, "wohnzimmer": 20.0, "vorraum": 21.0, "sohn": 18})
    assert c == [{"a": "kueche", "b": "wohnzimmer", "ta": 22.0, "tb": 20.0}]
    assert normalize_links([{"a": "a", "b": "b"}], known={"a"}) == []


def test_return_detection_delivery_round():
    """A delivery driver criss-crossing 8–15 km around home is not 'coming home'."""
    from datetime import datetime, timedelta
    from custom_components.smartheat.presence import Track, estimate_return
    t0 = datetime(2026, 11, 30, 11, 40)

    def run(dists, step=2, **kw):
        tr = Track()
        est = None
        for i, d in enumerate(dists):
            now = t0 + timedelta(minutes=step * i)
            tr.add(now, d)
            est = estimate_return("Sina", tr, now, 1.0, **kw)
        return est

    # short burst towards home inside the round (12 -> 8.2 km in 6 min, then away)
    assert run([12.5, 12.0, 11.0, 9.5, 8.2]) is None
    # steady drive home for 10 min at ~45 km/h -> predicted
    est = run([16.0, 14.5, 13.0, 11.5, 10.0, 8.5])
    assert est is not None and est.eta_minutes is not None and 10 < est.eta_minutes < 13
    # same drive, but this person only counts by distance (works nearby)
    assert run([16.0, 14.5, 13.0, 11.5, 10.0, 8.5], predict=False) is None
    assert run([3.0, 2.2, 1.5, 0.9], predict=False) is not None          # within 1 km
    # wobbling in the middle of an approach breaks "steady"
    assert run([16.0, 14.5, 15.5, 13.0, 11.5, 10.0]) is None


def test_ac_decisions_and_costs():
    from custom_components.smartheat.ac import UnitInputs, cop_at, decide_unit, heat_cost_ac, heat_cost_oil
    assert abs(cop_at(7) - 3.2) < 1e-9 and cop_at(-30) == 1.5
    assert abs(heat_cost_oil(1.10) - 0.1294) < 0.001           # 1,10 €/l, 85 %
    assert heat_cost_ac(0.30, 7) < heat_cost_oil(1.10)          # mild: AC cheaper
    assert heat_cost_ac(0.30, -10) > heat_cost_oil(1.10)        # very cold: oil cheaper
    base = dict(heating_season=True, avg_cur=19.0, avg_target=21.0, window_open=False, someone_home=True)
    # radiators cannot keep up -> help, but only after the minimum time
    assert decide_unit(UnitInputs(**base)).mode is None
    d = decide_unit(UnitInputs(**base, gap_long_enough=True))
    assert (d.mode, d.target, d.reason) == ("heat", 21.0, "support")
    # keeps helping until nearly there, then stops
    assert decide_unit(UnitInputs(**{**base, "avg_cur": 20.7}, running="heat:support")).reason == "support"
    assert decide_unit(UnitInputs(**{**base, "avg_cur": 20.9}, running="heat:support")).mode is None
    # cheaper than oil -> heats as main source (only with someone at home) – but only when needed
    assert decide_unit(UnitInputs(**{**base, "avg_cur": 20.6}, heat_mode="cheaper", cheaper=True)).reason == "cheaper"
    assert decide_unit(UnitInputs(**{**base, "avg_cur": 20.8}, heat_mode="cheaper", cheaper=True)).mode is None
    assert decide_unit(UnitInputs(**{**base, "avg_cur": 21.2}, heat_mode="cheaper", cheaper=True, running="heat:cheaper")).reason == "cheaper"
    assert decide_unit(UnitInputs(**{**base, "avg_cur": 21.3}, heat_mode="cheaper", cheaper=True, running="heat:cheaper")).mode is None
    # reported case: rooms 21.5 °C, target 20.7 °C -> must not heat
    assert decide_unit(UnitInputs(**{**base, "avg_cur": 21.5, "avg_target": 20.7}, heat_mode="cheaper", cheaper=True)).mode is None
    assert decide_unit(UnitInputs(**{**base, "avg_cur": 20.6, "someone_home": False}, heat_mode="cheaper", cheaper=True)).mode is None
    # solar first, with boost
    assert decide_unit(UnitInputs(**base, pv_on=True)).target == 22.0
    assert decide_unit(UnitInputs(**{**base, "avg_cur": 21.8}, pv_on=True)).mode is None
    # wood stove running: no AC heating at all (wood is free), not even with solar
    assert decide_unit(UnitInputs(**base, gap_long_enough=True, wood_on=True)).mode is None
    assert decide_unit(UnitInputs(**base, pv_on=True, wood_on=True)).mode is None
    assert decide_unit(UnitInputs(**{**base, "avg_cur": 20.6}, heat_mode="cheaper", cheaper=True, wood_on=True)).mode is None
    # too cold outside, window open
    assert decide_unit(UnitInputs(**base, gap_long_enough=True, outdoor=-20)).mode is None
    assert decide_unit(UnitInputs(**{**base, "window_open": True}, gap_long_enough=True)).mode is None
    # summer: cooling
    summer = dict(heating_season=False, avg_cur=26.0, avg_target=None, window_open=False, someone_home=True, cool_enabled=True)
    assert decide_unit(UnitInputs(**summer)).mode == "cool"
    assert decide_unit(UnitInputs(**{**summer, "avg_cur": 24.8})).mode is None                 # below start
    assert decide_unit(UnitInputs(**{**summer, "avg_cur": 23.8}, running="cool")).mode == "cool"   # hysteresis
    assert decide_unit(UnitInputs(**{**summer, "someone_home": False})).mode is None
    assert decide_unit(UnitInputs(**{**summer, "someone_home": False}, pv_on=True)).reason == "cool_pv"
    assert decide_unit(UnitInputs(**summer, cool_allowed_now=False)).mode is None


def test_airing_check():
    from custom_components.smartheat.climate_calc import airing_check, rh_from_abs, absolute_humidity
    assert abs(rh_from_abs(21, absolute_humidity(21, 55)) - 55) < 0.01
    # 2 min: never decide yet
    assert airing_check(21, 2, 8, 20, 50, 60).result is None
    # air exchanged: room 19 °C at 50 % -> back at 21 °C only ~44 %
    c = airing_check(21, 5, 8, 19, 50, 60)
    assert c.result == "done" and 40 < c.rh_after < 46
    # still humid (shower steam), room still warm -> keep going
    assert airing_check(21, 5, 8, 20.5, 70, 60).result is None
    # cooled down 3 K but still humid -> close anyway
    c = airing_check(21, 7, 8, 18, 75, 60)
    assert c.result == "cold" and c.rh_after > 55
    # twice the planned time -> close, longer doesn't help
    assert airing_check(21, 16, 8, 20, 72, 60).result == "max"
    # CO2 must be down too
    assert airing_check(21, 5, 8, 20, 45, 60, co2_now=1100).result is None
    assert airing_check(21, 5, 8, 20, 45, 60, co2_now=700).result == "done"


def test_ventilation_uses_outdoor_air():
    from custom_components.smartheat.climate_calc import mould_risk, ventilation_advice
    # winter, even rain at 100 %: cold air holds little water -> airing dries, with expected result
    a = ventilation_advice(21, 68, 2, 100, 60)
    assert a.recommended and a.rh_after < 45 and "Danach etwa" in a.reason
    # muggy summer day: more water outside than inside -> useless
    a = ventilation_advice(23, 65, 27, 70, 60)
    assert not a.recommended and a.level == "useless"
    # mild and damp: helps only a little -> no nagging
    a = ventilation_advice(20, 63, 15, 80, 60)
    assert not a.recommended and a.level == "little" and a.rh_after > 58
    # cool cellar/workshop in summer: warm humid air would condense on the walls
    m = mould_risk(16, 70, 25)
    a = ventilation_advice(16, 70, 25, 75, 60, m)
    assert not a.recommended and a.level == "harmful"


def test_ac_measured_power_helpers():
    from custom_components.smartheat.ac import counter_delta, learn_power, pick_kwh
    assert learn_power(None, 0, 900) == (900, 1)
    pw, n = 900, 1
    for _ in range(100):
        pw, n = learn_power(pw, n, 700)
    assert 699 < pw < 705 and n == 101
    assert counter_delta(None, 5) is None and counter_delta(10, 9) is None and counter_delta(10, 20) is None
    assert abs(counter_delta(10, 10.05) - 0.05) < 1e-9
    assert pick_kwh(0.52, 0.5, 60) == (0.52, "counter")      # agree: the counter is exact
    assert pick_kwh(5.0, 0.5, 60) == (0.5, "power")          # counter ×10: not believed
    assert pick_kwh(0.3, 0, 0) == (0.3, "counter")           # no power sensor
    assert pick_kwh(0, 0.2, 20) == (0.2, "power")
    assert pick_kwh(0, 0, 5) == (0.0, "none")


def test_oil_check_burner_vs_tank_gauge():
    from custom_components.smartheat.energy import oil_check
    snaps = [{"at": f"2026-12-{d:02d}T07:00:00+01:00", "level": 2000 - 9 * (d - 1), "bmin": 240 * (d - 1), "off": 0}
             for d in range(1, 9)]                     # 9 l/day by the gauge, 4 h burner/day
    assert oil_check(snaps[:3], 2.26)["state"] == "learning"          # < 5 days
    chk = oil_check(snaps, 2.26)
    # shortest window >= 5 days and >= 25 l: 5 days, 45 l vs 20 h * 2.26 = 45.2 l
    assert chk["state"] == "ok" and chk["days"] == 5.0 and chk["fox"] == 45
    assert abs(chk["factor"] - 0.996) < 0.01 and abs(chk["lph"] - 2.25) < 0.01
    # gauge says 40 % more than the burner: not believed, warning
    bad = [dict(s, level=2000 - 12.6 * i) for i, s in enumerate(snaps)]
    chk = oil_check(bad, 2.26)
    assert chk["state"] == "mismatch" and chk["lph"] is None and chk["factor"] > 1.25
    # boiler data missing for half a day in the window: no verdict
    gaps = [dict(s, off=s["off"] + (720 if i >= 6 else 0)) for i, s in enumerate(snaps)]
    assert oil_check(gaps, 2.26)["state"] == "gaps"


def test_circuit_plan_from_room_schedules():
    from custom_components.smartheat.circuit import recommend
    from custom_components.smartheat.schedule import day_values
    days = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
    kitchen = {d: [{"start": "00:00", "temp": 17}, {"start": "05:00", "temp": 22}, {"start": "21:30", "temp": 18}] for d in days}
    kitchen["sat"] = kitchen["sun"] = [{"start": "00:00", "temp": 17}, {"start": "07:00", "temp": 22}, {"start": "22:00", "temp": 18}]
    wc = {d: [{"start": "00:00", "temp": 17}, {"start": "06:00", "temp": 21}, {"start": "08:00", "temp": 17},
              {"start": "11:00", "temp": 21}, {"start": "12:00", "temp": 17}, {"start": "17:00", "temp": 21},
              {"start": "22:40", "temp": 17}] for d in days}
    cellar = {d: [{"start": "00:00", "temp": 10}] for d in days}
    rooms = [{"name": "Küche", "days": [day_values(kitchen, None, i) for i in range(7)], "lead": 120},
             {"name": "WC", "days": [day_values(wc, None, i) for i in range(7)], "lead": 30},
             {"name": "Werkstatt", "days": [day_values(cellar, None, i) for i in range(7)], "lead": 0}]
    plan = recommend(rooms)
    assert plan["groups"][0] == {"days": "Mo–Fr", "periods": [{"start": "03:00", "end": "22:45", "first": "Küche", "last": "WC"}]}
    assert plan["groups"][1]["days"] == "Sa–So" and plan["groups"][1]["periods"][0]["start"] == "05:00"


def test_burner_counters_at_gauge_measurement_time():
    from custom_components.smartheat.energy import counter_log_add, counters_at, reading_rows
    log = []
    m0 = 29_000_000
    btot = off = 0
    for m in range(m0, m0 + 600):                       # burner on 100-160 and 300-330, offline 400-420
        burner, offline = (100 <= m - m0 < 160 or 300 <= m - m0 < 330), 400 <= m - m0 < 420
        counter_log_add(log, m, btot, off, burner, offline)
        btot += burner
        off += offline
    assert len(log) < 10
    assert counters_at(log, m0 - 1) is None
    assert counters_at(log, m0 + 50) == (0, 0)
    assert counters_at(log, m0 + 130) == (30, 0)
    assert counters_at(log, m0 + 200) == (60, 0)
    assert counters_at(log, m0 + 450) == (90, 20)
    snaps = [{"at": "2026-12-01T07:12:00+00:00", "level": 2000, "bmin": 0, "off": 0},
             {"at": "2026-12-02T07:12:00+00:00", "level": 1990, "bmin": 240, "off": 0}]
    assert reading_rows(snaps, 2.26) == [{"from": snaps[0]["at"], "to": snaps[1]["at"], "hours": 24.0, "fox": 10,
                                          "burner_h": 4.0, "burner": 9.0, "gaps_min": 0}]


def test_wood_refill_night_window():
    """No "Holz nachlegen" at night: 22:00–05:30 Mon–Fri, 22:00–07:30 Sat/Sun and free days."""
    from datetime import date, datetime
    from types import SimpleNamespace
    from custom_components.smartheat.notify import Notifier
    mgr = SimpleNamespace(store=SimpleNamespace(settings={}), free_days={date(2026, 12, 8): "Mariä Empfängnis"})
    n = Notifier.__new__(Notifier)
    n.manager = mgr
    at = lambda d, hm: datetime(2026, 12, d, *map(int, hm.split(":")))  # noqa: E731  (7.12.2026 = Monday)
    assert n.wood_night(at(7, "22:00")) and n.wood_night(at(7, "23:59"))
    assert not n.wood_night(at(7, "21:59"))
    assert n.wood_night(at(9, "05:29")) and not n.wood_night(at(9, "05:30"))     # Wednesday
    assert n.wood_night(at(8, "07:00")) and not n.wood_night(at(8, "07:30"))     # public holiday
    assert n.wood_night(at(12, "07:29")) and not n.wood_night(at(12, "07:30"))   # Saturday
    assert n.wood_night(at(13, "06:00")) and not n.wood_night(at(14, "06:00"))   # Sunday / Monday
