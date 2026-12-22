"""Integration tests against a real Home Assistant core."""
import asyncio
import json
from types import SimpleNamespace
from datetime import timedelta

import pytest
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.smartheat.const import DOMAIN
from custom_components.smartheat.room import RoomController


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    yield


@pytest.fixture
async def setup(hass: HomeAssistant, hass_ws_client, monkeypatch):
    area = ar.async_get(hass).async_create("Bad")
    reg = er.async_get(hass)
    for domain, uid, oid in (("climate", "trv1", "bad_trv"), ("binary_sensor", "win1", "bad_fenster")):
        entry = reg.async_get_or_create(domain, "test", uid, suggested_object_id=oid)
        reg.async_update_entity(entry.entity_id, area_id=area.id)

    calls = []

    def _state(hvac="heat", temp=20.0):
        hass.states.async_set("climate.bad_trv", hvac, {
            "hvac_modes": ["off", "auto", "heat"], "temperature": temp,
            "current_temperature": 19.5, "min_temp": 4, "max_temp": 35, "target_temp_step": 0.5,
        })

    async def _svc(call: ServiceCall):
        calls.append((call.service, dict(call.data)))
        st = hass.states.get("climate.bad_trv")
        if call.service == "set_hvac_mode":
            _state(call.data["hvac_mode"], st.attributes["temperature"])
        else:
            _state(st.state, call.data["temperature"])

    _state()
    hass.states.async_set("binary_sensor.bad_fenster", "off", {"device_class": "window"})
    async def _call(self, service, data):
        await _svc(ServiceCall(hass, "climate", service, data))

    monkeypatch.setattr(RoomController, "_call", _call)

    assert await async_setup_component(hass, "http", {})
    entry = MockConfigEntry(domain=DOMAIN, data={})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    client = await hass_ws_client(hass)
    return area, calls, client, _state, hass_ws_client


async def test_room_flow(hass, setup, freezer):
    area, calls, client, set_state, ws_factory = setup

    await client.send_json({"id": 1, "type": "smartheat/candidates"})
    res = (await client.receive_json())["result"]
    bad = next(a for a in res if a["area_id"] == area.id)
    assert bad["climates"][0]["entity_id"] == "climate.bad_trv"
    assert bad["windows"][0]["entity_id"] == "binary_sensor.bad_fenster"

    flat = {d: [{"start": "00:00", "temp": 22.0}] for d in ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]}
    await client.send_json({"id": 2, "type": "smartheat/room/save", "area_id": area.id, "room": {
        "thermostats": [{"entity_id": "climate.bad_trv"}], "schedule": flat, "window_open_delay": 1,
    }})
    msg = await client.receive_json()
    assert msg["success"], msg
    await hass.async_block_till_done()
    assert hass.states.get("climate.bad_trv").attributes["temperature"] == 22.0
    assert hass.states.get(f"climate.smartheat_{area.id}").attributes["temperature"] == 22.0
    assert hass.states.get(f"sensor.smartheat_{area.id}_status").state == "schedule"
    # mock thermostat (like the Aqara E1) reports no hvac_action -> inferred from 19.5 < 22
    st = hass.data[DOMAIN]["manager"].rooms[area.id].status()
    assert st["heating"] and st["thermostats"][0]["heating_inferred"]

    # window open -> after delay the TRV goes off
    hass.states.async_set("binary_sensor.bad_fenster", "on", {"device_class": "window"})
    await hass.async_block_till_done()
    assert hass.states.get("climate.bad_trv").state == "heat"
    freezer.tick(timedelta(seconds=61))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert hass.states.get("climate.bad_trv").state == "off"
    assert hass.states.get(f"sensor.smartheat_{area.id}_status").state == "window"

    # window closed -> back to schedule after close delay
    hass.states.async_set("binary_sensor.bad_fenster", "off", {"device_class": "window"})
    await hass.async_block_till_done()
    freezer.tick(timedelta(seconds=200))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert hass.states.get("climate.bad_trv").state == "heat"
    assert hass.states.get("climate.bad_trv").attributes["temperature"] == 22.0

    # manual change on the device -> override
    freezer.tick(timedelta(seconds=300))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    set_state("heat", 24.0)
    await hass.async_block_till_done()
    assert hass.states.get(f"sensor.smartheat_{area.id}_status").state == "override"
    assert hass.states.get(f"climate.smartheat_{area.id}").attributes["temperature"] == 24.0

    # clear override from the room entity
    await hass.services.async_call("climate", "set_hvac_mode",
                                   {"entity_id": f"climate.smartheat_{area.id}", "hvac_mode": "auto"}, blocking=True)
    await hass.async_block_till_done()
    assert hass.states.get("climate.bad_trv").attributes["temperature"] == 22.0

    client = await ws_factory(hass)
    await client.send_json({"id": 3, "type": "smartheat/room/delete", "area_id": area.id})
    assert (await client.receive_json())["success"]
    await hass.async_block_till_done()
    assert hass.states.get(f"climate.smartheat_{area.id}") is None


async def test_device_schedule_push(hass, setup, monkeypatch):
    area, calls, client, _, _ = setup
    published, subs = [], {}

    async def _pub(call):
        published.append(dict(call.data))

    async def _sub(self, topic, cb):
        subs[topic] = cb
        return lambda: subs.pop(topic, None)

    monkeypatch.setattr(RoomController, "_mqtt_subscribe", _sub)
    hass.services.async_register("mqtt", "publish", _pub)
    await client.send_json({"id": 10, "type": "smartheat/room/save", "area_id": area.id, "room": {
        "thermostats": [{"entity_id": "climate.bad_trv", "kind": "sonoff_trvzb", "z2m_name": "Bad TRV"}],
        "night_setback": {"enabled": True, "start": "23:00", "end": "05:00", "temp": 16},
    }})
    assert (await client.receive_json())["success"]
    await hass.async_block_till_done(wait_background_tasks=False)
    assert published[0]["topic"] == "zigbee2mqtt/Bad TRV/set"
    sent = json.loads(published[0]["payload"])
    assert sent["weekly_schedule_monday"] == "00:00/16 05:00/17 06:00/21 22:00/17 23:00/16"
    # no Z2M text entities known -> legacy format is sent as well
    assert "weekly_schedule" in json.loads(published[1]["payload"])
    # backup active -> Sonoff runs in "auto" so the device follows its own schedule if HA is down
    assert hass.states.get("climate.bad_trv").state == "auto"

    room = hass.data[DOMAIN]["manager"].rooms[area.id]
    assert room.status()["thermostats"][0]["device_push"]["status"] == "pending"
    # Zigbee2MQTT answers with the new device state
    for _ in range(20):
        if "zigbee2mqtt/Bad TRV" in subs:
            break
        await asyncio.sleep(0)
    subs["zigbee2mqtt/Bad TRV"](SimpleNamespace(payload=json.dumps({**sent, "battery": 90})))
    for _ in range(20):
        await asyncio.sleep(0)
    assert room.status()["thermostats"][0]["device_push"]["status"] == "confirmed"


async def test_humidity_outdoor_and_labels(hass, setup, freezer):
    area, calls, client, set_state, ws_factory = setup
    reg = er.async_get(hass)
    hum = reg.async_get_or_create("sensor", "test", "hum1", suggested_object_id="bad_feuchte")
    reg.async_update_entity(hum.entity_id, area_id=area.id)
    hass.states.async_set("sensor.bad_feuchte", "72", {"device_class": "humidity", "unit_of_measurement": "%"})
    hass.states.async_set("weather.home", "cloudy", {"temperature": 2.0, "humidity": 80})

    # a Zigbee2MQTT child lock switch on the thermostat's device
    from homeassistant.helpers import device_registry as dr
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    dev = dr.async_get(hass).async_get_or_create(config_entry_id=entry.entry_id, identifiers={("mqtt", "zigbee2mqtt_0xabc")}, name="Bad TRV")
    reg.async_update_entity("climate.bad_trv", device_id=dev.id)
    lock = reg.async_get_or_create("switch", "mqtt", "0xabc_child_lock_zigbee2mqtt", device_id=dev.id,
                                   suggested_object_id="bad_trv_child_lock", original_name="Child lock")
    hass.states.async_set(lock.entity_id, "off", {"friendly_name": "Bad TRV Child lock"})

    # flat 18 °C below the measured 19.5 °C: no heating, whatever the time of day
    # (the result used to depend on the clock)
    cool = {d: [{"start": "00:00", "temp": 18.0}] for d in ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]}
    await client.send_json({"id": 20, "type": "smartheat/room/save", "area_id": area.id, "push": False, "room": {
        "thermostats": [{"entity_id": "climate.bad_trv"}], "schedule": cool, "night_setback": {"enabled": False}}})
    assert (await client.receive_json())["success"]
    await hass.async_block_till_done()

    freezer.tick(timedelta(seconds=61))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()

    client = await ws_factory(hass)
    await client.send_json({"id": 21, "type": "smartheat/status"})
    res = (await client.receive_json())["result"]
    room = res["rooms"][area.id]
    assert res["house"]["outdoor_temp"] == 2.0 and res["house"]["outdoor_source"] == "weather.home"
    assert room["current_humidity"] == 72.0
    assert room["ventilation"]["recommended"] and room["ventilation"]["minutes"] == 8
    assert room["mould"]["level"] in ("elevated", "high")
    assert room["today"]["heating"] == 0
    assert hass.states.get(f"binary_sensor.smartheat_{area.id}_ventilate").state == "on"
    assert hass.states.get(f"sensor.smartheat_{area.id}_humidity").state == "72.0"
    assert hass.states.get("sensor.smartheat_house_outdoor_temperature").state == "2.0"

    await client.send_json({"id": 22, "type": "smartheat/device_entities", "area_id": area.id})
    ents = (await client.receive_json())["result"]["climate.bad_trv"]
    assert ents[0]["label"] == "Kindersicherung" and ents[0]["group"] == "setting"
    assert ents[0]["state_label"] == "Aus"


async def test_heat_rate_learning(hass, setup, freezer):
    area, calls, client, set_state, ws_factory = setup
    reg = er.async_get(hass)
    t = reg.async_get_or_create("sensor", "test", "temp1", suggested_object_id="bad_temp")
    reg.async_update_entity(t.entity_id, area_id=area.id)
    hass.states.async_set("sensor.bad_temp", "18.0", {"device_class": "temperature"})
    flat = {d: [{"start": "00:00", "temp": 21.0}] for d in ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]}
    await client.send_json({"id": 30, "type": "smartheat/room/save", "area_id": area.id, "push": False, "room": {
        "thermostats": [{"entity_id": "climate.bad_trv"}], "schedule": flat}})
    assert (await client.receive_json())["success"]
    await hass.async_block_till_done()
    room = hass.data[DOMAIN]["manager"].rooms[area.id]
    assert room.heat_rate() == (1.5, False)
    for minute, temp in ((1, 18.0), (31, 19.5), (61, 20.8)):
        freezer.tick(timedelta(minutes=30 if minute > 1 else 1))
        hass.states.async_set("sensor.bad_temp", str(temp), {"device_class": "temperature"})
        async_fire_time_changed(hass)
        await hass.async_block_till_done()
    rate, learned = room.heat_rate()
    assert learned and 2.5 < rate < 3.0   # 2.8 °C in 60 min


async def test_presence_vacation_notify_external(hass, setup, freezer, monkeypatch):
    area, calls, client, set_state, ws_factory = setup
    reg = er.async_get(hass)
    t = reg.async_get_or_create("sensor", "test", "temp2", suggested_object_id="bad_raumtemp")
    reg.async_update_entity(t.entity_id, area_id=area.id)
    hass.states.async_set("sensor.bad_raumtemp", "19.0", {"device_class": "temperature"})
    hass.states.async_set("zone.home", "0", {"latitude": 48.0, "longitude": 11.0})
    hass.states.async_set("person.max", "not_home", {"latitude": 48.5, "longitude": 11.0})  # ~55 km away
    notes, published = [], []

    async def _notify(call):
        notes.append(dict(call.data))

    async def _pub(call):
        published.append(json.loads(call.data["payload"]))

    hass.services.async_register("notify", "mobile_app_max", _notify)
    hass.services.async_register("mqtt", "publish", _pub)

    client = await ws_factory(hass)
    await client.send_json({"id": 40, "type": "smartheat/settings/save", "settings": {
        "presence_enabled": True, "away_delay": 1, "away_temp": 16, "window_long_minutes": 2,
        "notify_targets": [{"service": "notify.mobile_app_max", "name": "Max",
                            "events": ["window_long", "away", "returning"]}],
        "notify_quiet_start": "", "notify_quiet_end": ""}})
    assert (await client.receive_json())["success"]
    flat = {d: [{"start": "00:00", "temp": 21.0}] for d in ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]}
    await client.send_json({"id": 41, "type": "smartheat/room/save", "area_id": area.id, "push": False, "room": {
        "thermostats": [{"entity_id": "climate.bad_trv", "kind": "aqara_e1", "z2m_name": "Bad E1",
                         "device_backup": False, "external_sensor": True}], "schedule": flat}})
    assert (await client.receive_json())["success"]
    await hass.async_block_till_done()

    async def tick(minutes=1):
        freezer.tick(timedelta(minutes=minutes))
        async_fire_time_changed(hass)
        await hass.async_block_till_done()

    await tick()
    room = hass.data[DOMAIN]["manager"].rooms[area.id]
    mgr = hass.data[DOMAIN]["manager"]
    # the Aqara is switched to its external sensor first – the value follows separately
    # (a value sent together with the switch is dropped by the device)
    assert {"sensor": "external"} in published
    assert not any("sensor" in p and "external_temperature_input" in p for p in published)
    await tick()
    assert {"external_temperature_input": 19.0} in published
    assert mgr.presence == "away" and room.decision.reason == "away" and room.decision.temp == 16
    assert any(n["title"] == "Niemand zu Hause" for n in notes)

    # Max drives home: 55 km -> 20 km in 30 min = 70 km/h, ETA ~17 min < heat-up time
    for lat in (48.45, 48.35, 48.25, 48.18):
        hass.states.async_set("person.max", "not_home", {"latitude": lat, "longitude": 11.0})
        await tick(8)
    assert mgr.presence == "returning", mgr.house_status()
    assert room.decision.reason in ("schedule", "preheat") and room.decision.temp == 21
    assert any(n["title"] == "Willkommen zurück" for n in notes)
    hass.states.async_set("person.max", "home", {"latitude": 48.0, "longitude": 11.0})
    await tick()
    assert mgr.presence == "home"

    # window open too long -> notification
    hass.states.async_set("binary_sensor.bad_fenster", "on", {"device_class": "window"})
    await hass.async_block_till_done()
    await tick(3)
    assert any("Fenster offen" in n["title"] for n in notes)

    # vacation
    hass.states.async_set("binary_sensor.bad_fenster", "off", {"device_class": "window"})
    await hass.async_block_till_done()
    await tick(2)
    now = dt_util.now()
    await mgr.async_save_settings({
        "vacation_start": (now - timedelta(hours=1)).isoformat(),
        "vacation_end": (now + timedelta(days=3)).isoformat(), "vacation_temp": 14.0})
    await tick(3)
    assert room.decision.reason == "vacation" and room.decision.temp == 14


async def test_boost_drop_vacation_helper(hass, setup, freezer):
    area, calls, client, set_state, ws_factory = setup
    reg = er.async_get(hass)
    t = reg.async_get_or_create("sensor", "test", "temp3", suggested_object_id="bad_t3")
    reg.async_update_entity(t.entity_id, area_id=area.id)
    hass.states.async_set("sensor.bad_t3", "21.0", {"device_class": "temperature"})
    hass.states.async_set("input_boolean.urlaub", "off")
    flat = {d: [{"start": "00:00", "temp": 21.0}] for d in ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]}
    await client.send_json({"id": 50, "type": "smartheat/room/save", "area_id": area.id, "push": False, "room": {
        "thermostats": [{"entity_id": "climate.bad_trv"}], "schedule": flat, "window_drop_detect": True}})
    assert (await client.receive_json())["success"]
    await hass.async_block_till_done()
    mgr = hass.data[DOMAIN]["manager"]
    room = mgr.rooms[area.id]

    await hass.services.async_call(DOMAIN, "boost", {"area": area.id, "temperature": 25, "minutes": 20}, blocking=True)
    assert room.decision.reason == "override" and room.decision.temp == 25 and room.override["boost"]
    await hass.services.async_call(DOMAIN, "reset", {"area": [area.id]}, blocking=True)
    assert room.decision.reason == "schedule"

    # sudden drop 21 -> 19.8 within 2 min -> heating pause
    freezer.tick(timedelta(minutes=1))
    hass.states.async_set("sensor.bad_t3", "20.4", {"device_class": "temperature"})
    await hass.async_block_till_done()
    freezer.tick(timedelta(minutes=1))
    hass.states.async_set("sensor.bad_t3", "19.8", {"device_class": "temperature"})
    await hass.async_block_till_done()
    assert room.decision.reason == "window" and room.status()["window_by_drop"]
    freezer.tick(timedelta(minutes=16))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert room.decision.reason == "schedule"

    # vacation helper switches vacation on immediately
    await mgr.async_save_settings({"vacation_entity": "input_boolean.urlaub", "vacation_temp": 15.0})
    hass.states.async_set("input_boolean.urlaub", "on")
    await hass.async_block_till_done()
    assert room.decision.reason == "vacation" and room.decision.temp == 15
    assert mgr.house_status()["vacation"]["source"] == "entity"
    hass.states.async_set("input_boolean.urlaub", "off")
    await hass.async_block_till_done()
    assert room.decision.reason == "schedule"


async def test_season_exercise_free_day(hass, setup, freezer):
    area, calls, client, set_state, ws_factory = setup
    # fixed time: a Wednesday 10:00 – no preheating for the next day, no Sunday
    _t = dt_util.now()
    _t = _t + timedelta(days=(2 - _t.weekday()) % 7 or 7)
    freezer.move_to(dt_util.as_utc(_t.replace(hour=10, minute=0, second=0, microsecond=0)))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    hass.states.async_set("input_boolean.heizsaison", "on")
    hass.states.async_set("binary_sensor.arbeitstag", "on")
    notes = []

    async def _notify(call):
        notes.append(dict(call.data))

    hass.services.async_register("notify", "mobile_app_x", _notify)
    sched = {d: [{"start": "00:00", "temp": 21.0}] for d in ["mon", "tue", "wed", "thu", "fri", "sat"]}
    sched["sun"] = [{"start": "00:00", "temp": 18.0}]
    await client.send_json({"id": 60, "type": "smartheat/room/save", "area_id": area.id, "push": False, "room": {
        "thermostats": [{"entity_id": "climate.bad_trv"}], "schedule": sched, "window_open_delay": 0}})
    assert (await client.receive_json())["success"]
    await hass.async_block_till_done()
    mgr = hass.data[DOMAIN]["manager"]
    room = mgr.rooms[area.id]
    await mgr.async_save_settings({
        "season_entity": "input_boolean.heizsaison", "free_day_entity": "binary_sensor.arbeitstag",
        "free_day_profile": "sun", "window_long_minutes": 5,
        "notify_targets": [{"service": "mobile_app_x", "events": ["window_long", "mould_risk"]}],
        "notify_quiet_start": "", "notify_quiet_end": ""})

    # free day -> Sunday profile
    if dt_util.now().weekday() != 6:
        assert room.decision.temp == 21.0
        hass.states.async_set("binary_sensor.arbeitstag", "off")
        await hass.async_block_till_done()
        assert room.decision.temp == 18.0 and mgr.house_status()["free_today"]
        hass.states.async_set("binary_sensor.arbeitstag", "on")
        await hass.async_block_till_done()

    # heating season off: thermostat off, open window ignored, no window push
    hass.states.async_set("input_boolean.heizsaison", "off")
    await hass.async_block_till_done()
    assert room.decision.reason == "season_off" and hass.states.get("climate.bad_trv").state == "off"
    hass.states.async_set("binary_sensor.bad_fenster", "on", {"device_class": "window"})
    await hass.async_block_till_done()
    for _ in range(7):
        freezer.tick(timedelta(minutes=1))
        async_fire_time_changed(hass)
        await hass.async_block_till_done()
    assert room.decision.reason == "season_off" and not notes

    # valve exercise: open fully, then back to off
    await mgr.async_start_exercise("manual")
    await hass.async_block_till_done()
    assert room.decision.reason == "exercise"
    assert hass.states.get("climate.bad_trv").state == "heat"
    assert hass.states.get("climate.bad_trv").attributes["temperature"] == 35
    freezer.tick(timedelta(minutes=6))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert room.decision.reason == "season_off" and hass.states.get("climate.bad_trv").state == "off"
    assert mgr.house_status()["exercise_last"] and mgr.house_status()["exercise_next"]
    # bleeding: all valves fully open for 15 min – also in a room switched off – and can be stopped early
    last = mgr.house_status()["exercise_last"]
    await hass.services.async_call("switch", "turn_on", {"entity_id": "switch.smartheat_house_bleed"}, blocking=True)
    await hass.async_block_till_done()
    assert hass.states.get("switch.smartheat_house_bleed").state == "on"
    assert room.decision.reason == "exercise" and hass.states.get("climate.bad_trv").attributes["temperature"] == 35
    assert mgr.house_status()["exercise_reason"] == "bleed" and mgr.house_status()["exercise_last"] == last
    freezer.tick(timedelta(minutes=10))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert room.decision.reason == "exercise"                                   # still open after 10 min
    await hass.services.async_call("switch", "turn_off", {"entity_id": "switch.smartheat_house_bleed"}, blocking=True)
    await hass.async_block_till_done()
    assert hass.states.get("switch.smartheat_house_bleed").state == "off"
    assert room.decision.reason == "season_off" and hass.states.get("climate.bad_trv").state == "off"
    assert mgr.house_status()["bleed_last"]


def now_seen_gap(room):
    return (dt_util.utcnow() - room._thermo_seen("climate.bad_trv")).total_seconds() / 60


async def test_silent_thermostat_is_asked_and_no_false_no_heat(hass, setup, freezer, monkeypatch):
    """A thermostat that stops answering: SmartHeat asks it (Zigbee2MQTT get), and instead of
    "radiator does not get warm" it reports the lost connection."""
    area, calls, client, set_state, ws_factory = setup
    published, events, notes = [], [], []

    async def _pub(call):
        published.append(dict(call.data))

    async def _notify(call):
        notes.append(dict(call.data))

    hass.services.async_register("mqtt", "publish", _pub)
    hass.services.async_register("notify", "mobile_app_x", _notify)
    hass.bus.async_listen(f"{DOMAIN}_event", lambda e: events.append(dict(e.data)))
    hass.states.async_set("sensor.bad_room_temp", "15.8", {"device_class": "temperature", "unit_of_measurement": "°C"})
    flat = {d: [{"start": "00:00", "temp": 21.0}] for d in ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]}
    await client.send_json({"id": 71, "type": "smartheat/room/save", "area_id": area.id, "push": False, "room": {
        "thermostats": [{"entity_id": "climate.bad_trv", "kind": "sonoff_trvzb", "z2m_name": "WC TRV"}],
        "temperature_sensors": ["sensor.bad_room_temp"], "schedule": flat}})
    assert (await client.receive_json())["success"]
    await hass.async_block_till_done()
    mgr = hass.data[DOMAIN]["manager"]
    room = mgr.rooms[area.id]
    await mgr.async_save_settings({"notify_targets": [{"service": "mobile_app_x", "events": ["no_heat"]}],
                                   "notify_quiet_start": "", "notify_quiet_end": "", "notify_presence": False})
    set_state("heat", 21.0)
    await hass.async_block_till_done()

    async def minutes(n, sensor=True):
        for _ in range(n):
            freezer.tick(timedelta(minutes=1))
            if sensor:      # the room sensor keeps reporting, the thermostat does not
                hass.states.async_set("sensor.bad_room_temp", "15.8", {"device_class": "temperature", "unit_of_measurement": "°C"})
            async_fire_time_changed(hass)
            await hass.async_block_till_done()

    gets = lambda: [p for p in published if p["topic"] == "zigbee2mqtt/WC TRV/get"]  # noqa: E731
    await minutes(55)
    assert not gets() and not room.link_problem()
    for _ in range(60):                               # silent for an hour (after its last message) -> asked once
        if gets():
            break
        await minutes(1)
    assert len(gets()) == 1 and not room.link_problem()
    assert now_seen_gap(room) >= 60
    await minutes(12)                                 # no answer within 10 min -> connection problem
    assert room.link_problem("climate.bad_trv")
    await minutes(60)                                 # would be "not warm" by now: suppressed
    assert room.no_heat is None and not any(e["type"] == "no_heat" for e in events)
    assert len(gets()) >= 2                           # asked again every 30 minutes
    await minutes(20)
    silent = [e for e in events if e["type"] == "thermostat_silent"]
    assert len(silent) == 1 and silent[0]["entity_id"] == "climate.bad_trv" and silent[0]["tries"] >= 2
    assert any("antwortet nicht" in n["title"] for n in notes)
    st = mgr.rooms_status()[area.id] if hasattr(mgr, "rooms_status") else room.status()
    assert st["silent_thermostats"][0]["entity_id"] == "climate.bad_trv"
    # it answers again -> fine again, no new message
    th = hass.states.get("climate.bad_trv")
    hass.states.async_set("climate.bad_trv", th.state, th.attributes)
    await minutes(2)
    assert not room.link_problem() and room.status()["silent_thermostats"] == []
    assert mgr.notification_resolved("thermostat_silent", area.id, {"entity_id": "climate.bad_trv"})


async def test_aqara_radiator_warm_valve_alarm_and_silence(hass, setup, freezer):
    """Aqara E1 as Zigbee2MQTT creates it (own entities "Temperatur" and "Problem" on the device):
    warm valve -> no "does not get warm"; "Problem" -> own message + automatic calibration;
    it cannot be asked, so only its own messages count."""
    from homeassistant.helpers import entity_registry as er
    area, calls, client, set_state, ws_factory = setup
    published, events = [], []

    async def _pub(call):
        published.append(dict(call.data))

    hass.services.async_register("mqtt", "publish", _pub)
    hass.bus.async_listen(f"{DOMAIN}_event", lambda e: events.append(dict(e.data)))
    temp = {"device_class": "temperature", "unit_of_measurement": "°C"}
    hass.states.async_set("sensor.bad_room_temp", "20.1", temp)
    flat = {d: [{"start": "00:00", "temp": 21.5}] for d in ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]}
    await client.send_json({"id": 72, "type": "smartheat/room/save", "area_id": area.id, "push": False, "room": {
        "thermostats": [{"entity_id": "climate.bad_trv", "kind": "aqara_e1", "z2m_name": "WC TRV"}],
        "temperature_sensors": ["sensor.bad_room_temp"], "schedule": flat}})
    assert (await client.receive_json())["success"]
    await hass.async_block_till_done()
    mgr = hass.data[DOMAIN]["manager"]
    room = mgr.rooms[area.id]
    from homeassistant.helpers import device_registry as dr
    reg = er.async_get(hass)
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    dev_id = dr.async_get(hass).async_get_or_create(config_entry_id=entry.entry_id,
                                                    identifiers={("mqtt", "zigbee2mqtt_0xabc")}, name="WC TRV").id
    reg.async_update_entity("climate.bad_trv", device_id=dev_id)
    devt = reg.async_get_or_create("sensor", "mqtt", "0xabc_device_temperature_zigbee2mqtt", device_id=dev_id,
                                   suggested_object_id="wc_trv_temperatur").entity_id
    prob = reg.async_get_or_create("binary_sensor", "mqtt", "0xabc_valve_alarm_zigbee2mqtt", device_id=dev_id,
                                   suggested_object_id="wc_trv_problem").entity_id
    set_state("heat", 21.5)
    await hass.async_block_till_done()

    async def minutes(n, valve=None, problem="off"):
        for _ in range(n):
            freezer.tick(timedelta(minutes=1))
            hass.states.async_set("sensor.bad_room_temp", "20.1", temp)
            hass.states.async_set(devt, str(valve), temp)                       # the thermostat reports
            hass.states.async_set(prob, problem, {"device_class": "problem"})
            async_fire_time_changed(hass)
            await hass.async_block_till_done()

    await minutes(100, valve=38.0)                     # hot water at the valve, room slow
    assert room.radiator_temp() == 38.0 and room.no_heat is None
    assert not any(e["type"] == "no_heat" for e in events)
    # "Problem" (valve detection) -> after 20 min its own message, calibration started, no generic message
    room._noheat = None
    await minutes(25, valve=21.0, problem="on")
    vp = [e for e in events if e["type"] == "valve_problem"]
    assert len(vp) == 1 and vp[0]["calibrated"]
    assert {"topic": "zigbee2mqtt/WC TRV/set", "payload": '{"calibrate": "calibrate"}'} in published
    title, body = mgr.notifier.message("valve_problem", area.id, vp[0])
    assert "Ventilproblem" in title and "Kalibrierung gestartet" in body
    assert room.status()["valve_problems"][0]["entity_id"] == "climate.bad_trv"
    await minutes(100, valve=21.0, problem="on")
    assert not any(e["type"] == "no_heat" for e in events) and len([e for e in events if e["type"] == "valve_problem"]) == 1
    assert not mgr.notification_resolved("valve_problem", area.id, {"entity_id": "climate.bad_trv"})
    # problem gone, valve stays cold -> now the real "does not get warm", with the value at the valve
    await minutes(35, valve=21.0)
    assert room.status()["valve_problems"] == [] and mgr.notification_resolved("valve_problem", area.id, {"entity_id": "climate.bad_trv"})
    room._noheat = None
    await minutes(100, valve=21.0)
    nh = [e for e in events if e["type"] == "no_heat"]
    assert nh and nh[0]["radiator"] == 21.0
    assert "Ventil misst das Thermostat nur 21" in mgr.notifier.message("no_heat", area.id, nh[0])[1]
    # silence: an E1 cannot be asked (no /get for its temperature) -> no request, judged by its messages
    for i in range(185):
        freezer.tick(timedelta(minutes=1))
        hass.states.async_set("sensor.bad_room_temp", "20.1", temp)
        async_fire_time_changed(hass)
        await hass.async_block_till_done()
        if i == 110:
            assert not room.link_problem("climate.bad_trv")     # under 2 hours: still fine
        if i == 125:
            assert room.link_problem("climate.bad_trv")
    assert not [p for p in published if p["topic"].endswith("/get")]
    assert [e for e in events if e["type"] == "thermostat_silent"][0]["tries"] == 0


async def test_aqara_valve_detection_kept_off(hass, setup, freezer):
    from homeassistant.helpers import device_registry as dr
    from homeassistant.helpers import entity_registry as er
    area, calls, client, set_state, ws_factory = setup
    published = []

    async def _pub(call):
        published.append(dict(call.data))

    hass.services.async_register("mqtt", "publish", _pub)
    await client.send_json({"id": 73, "type": "smartheat/room/save", "area_id": area.id, "push": False, "room": {
        "thermostats": [{"entity_id": "climate.bad_trv", "kind": "aqara_e1", "z2m_name": "WC TRV"}]}})
    assert (await client.receive_json())["success"]
    await hass.async_block_till_done()
    mgr = hass.data[DOMAIN]["manager"]
    reg = er.async_get(hass)
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    dev_id = dr.async_get(hass).async_get_or_create(config_entry_id=entry.entry_id,
                                                    identifiers={("mqtt", "zigbee2mqtt_0xabc")}, name="WC TRV").id
    reg.async_update_entity("climate.bad_trv", device_id=dev_id)
    vd = reg.async_get_or_create("switch", "mqtt", "0xabc_valve_detection_zigbee2mqtt", device_id=dev_id,
                                 suggested_object_id="wc_trv_valve_detection").entity_id
    off = {"topic": "zigbee2mqtt/WC TRV/set", "payload": '{"valve_detection": "OFF"}'}

    async def minutes(n):
        for _ in range(n):
            freezer.tick(timedelta(minutes=1))
            async_fire_time_changed(hass)
            await hass.async_block_till_done()

    hass.states.async_set(vd, "on")
    await minutes(2)
    assert published.count(off) == 1                        # found on -> switched off
    hass.states.async_set(vd, "off")
    await minutes(40)
    assert published.count(off) == 1                        # stays off -> nothing to do
    hass.states.async_set(vd, "on")                         # someone switched it on again
    await minutes(31)
    assert published.count(off) == 2
    await mgr.async_save_settings({"aqara_valve_detection_off": False})
    await minutes(61)
    assert published.count(off) == 2                        # setting off: SmartHeat leaves it alone


async def test_thermostat_warmer_than_room_no_false_alarm_and_compensation(hass, setup, freezer):
    """Like a Tado next to the radiator: it reports "heating", but already measures its own target
    (21 °C) while the room sensor shows 20 °C. Not a radiator fault – and SmartHeat raises the setpoint
    by the difference so the room reaches its target."""
    area, calls, client, set_state, ws_factory = setup
    events = []
    hass.bus.async_listen(f"{DOMAIN}_event", lambda e: events.append(dict(e.data)))
    temp = {"device_class": "temperature", "unit_of_measurement": "°C"}
    hass.states.async_set("sensor.wz_netatmo", "20.0", temp)
    flat = {d: [{"start": "00:00", "temp": 21.0}] for d in ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]}
    await client.send_json({"id": 74, "type": "smartheat/room/save", "area_id": area.id, "push": False, "room": {
        "thermostats": [{"entity_id": "climate.bad_trv", "kind": "generic"}],
        "temperature_sensors": ["sensor.wz_netatmo"], "schedule": flat}})
    assert (await client.receive_json())["success"]
    await hass.async_block_till_done()
    mgr = hass.data[DOMAIN]["manager"]
    room = mgr.rooms[area.id]

    def report(own=21.0):
        th = hass.states.get("climate.bad_trv")
        hass.states.async_set("climate.bad_trv", th.state, {**th.attributes, "current_temperature": own,
                                                             "hvac_action": "heating"})

    async def minutes(n, own=21.0):
        for _ in range(n):
            freezer.tick(timedelta(minutes=1))
            hass.states.async_set("sensor.wz_netatmo", "20.0", temp)
            report(own)
            async_fire_time_changed(hass)
            await hass.async_block_till_done()

    await mgr.async_save_settings({"sensor_compensation": False})
    await minutes(100)
    assert room.status_heating() and not room.status_heating_hard()
    assert room.no_heat is None and not any(e["type"] == "no_heat" for e in events)
    assert hass.states.get("climate.bad_trv").attributes["temperature"] == 21.0
    # compensation on: thermostat reads 1 K more than the room -> setpoint 22 °C
    await mgr.async_save_settings({"sensor_compensation": True})
    await minutes(2)
    assert hass.states.get("climate.bad_trv").attributes["temperature"] == 22.0
    assert room.status()["sensor_comp"] == {"climate.bad_trv": 1.0}
    # room arrives and overshoots: compensation steps back (not before 30 minutes)
    hass.states.async_set("sensor.wz_netatmo", "21.5", temp)
    for _ in range(31):
        freezer.tick(timedelta(minutes=1))
        hass.states.async_set("sensor.wz_netatmo", "21.5", temp)
        report(22.0)
        async_fire_time_changed(hass)
        await hass.async_block_till_done()
    assert room.status()["sensor_comp"] == {"climate.bad_trv": 0.5}      # (overshoot brake may lower more)
    # a thermostat that really heats (own reading far below its target) still counts
    report(own=19.0)
    assert room.status_heating_hard()


async def test_sensor_health_and_no_heat(hass, setup, freezer):
    from homeassistant.helpers import device_registry as dr
    area, calls, client, set_state, ws_factory = setup
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    reg = er.async_get(hass)
    dev = dr.async_get(hass).async_get_or_create(config_entry_id=entry.entry_id, identifiers={("test", "thsensor")}, name="Bad Sensor")
    temp = reg.async_get_or_create("sensor", "test", "t_dev", suggested_object_id="bad_dev_temp", device_id=dev.id)
    reg.async_update_entity(temp.entity_id, area_id=area.id)
    batt = reg.async_get_or_create("sensor", "test", "b_dev", suggested_object_id="bad_dev_batt", device_id=dev.id,
                                   original_device_class="battery")
    hass.states.async_set("sensor.bad_dev_temp", "18.0", {"device_class": "temperature"})
    hass.states.async_set("sensor.bad_dev_batt", "80", {"device_class": "battery"})
    notes = []

    async def _notify(call):
        notes.append(dict(call.data))

    hass.services.async_register("notify", "mobile_app_x", _notify)
    flat = {d: [{"start": "00:00", "temp": 21.0}] for d in ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]}
    await client.send_json({"id": 70, "type": "smartheat/room/save", "area_id": area.id, "push": False, "room": {
        "thermostats": [{"entity_id": "climate.bad_trv"}], "schedule": flat}})
    assert (await client.receive_json())["success"]
    await hass.async_block_till_done()
    mgr = hass.data[DOMAIN]["manager"]
    room = mgr.rooms[area.id]
    await mgr.async_save_settings({
        "notify_targets": [{"service": "mobile_app_x", "events": ["sensor_problem", "no_heat"]}],
        "notify_quiet_start": "", "notify_quiet_end": ""})
    set_state("heat", 21.0)   # thermostat itself measures 19.5, no hvac_action -> inferred heating
    await hass.async_block_till_done()

    async def minutes(n, report=True):
        for _ in range(n):
            freezer.tick(timedelta(minutes=1))
            if report:   # device keeps reporting (battery value unchanged) -> alive
                hass.states.async_set("sensor.bad_dev_batt", "80", {"device_class": "battery"})
                th = hass.states.get("climate.bad_trv")      # the thermostat reports as well
                hass.states.async_set("climate.bad_trv", th.state, th.attributes)
            async_fire_time_changed(hass)
            await hass.async_block_till_done()

    # radiator does not get warm: 18.0 °C for 90+ minutes while heating to 21
    await minutes(95)
    assert room.no_heat and any("nicht warm" in n["title"] for n in notes)
    assert not room.health                       # sensor alive thanks to battery reports
    assert room.current_temperature == 18.0

    # device goes silent for > 3 h -> stale, excluded, thermostat temperature used instead
    await minutes(185, report=False)
    issue = room.health["sensor.bad_dev_temp"]
    assert issue.kind == "stale"
    assert room.current_temperature == 19.5
    assert any("Temperatursensor prüfen" in n["title"] for n in notes)
    overview = room.sensor_overview()
    assert next(o for o in overview if o["entity_id"] == "sensor.bad_dev_temp")["excluded"]

    # it reports again -> healthy again
    hass.states.async_set("sensor.bad_dev_batt", "79", {"device_class": "battery"})
    await minutes(1)
    assert "sensor.bad_dev_temp" not in room.health


async def test_notifications_presence_groups(hass, setup):
    area, calls, client, set_state, ws_factory = setup
    got = {"papa": [], "mama": [], "kind": []}
    for who in got:
        async def _h(call, who=who):
            got[who].append(dict(call.data))
        hass.services.async_register("notify", f"mobile_app_{who}", _h)
    assert await async_setup_component(hass, "notify", {"notify": [
        {"platform": "group", "name": "familie", "services": [
            {"action": "mobile_app_papa"}, {"action": "mobile_app_mama"}, {"action": "mobile_app_kind"}]},
        {"platform": "group", "name": "eltern", "services": [{"action": "mobile_app_papa"}, {"action": "mobile_app_mama"}]},
    ]})
    await hass.async_block_till_done()
    hass.states.async_set("person.papa", "home")
    hass.states.async_set("person.mama", "not_home")
    hass.states.async_set("person.kind", "home")
    await client.send_json({"id": 80, "type": "smartheat/room/save", "area_id": area.id, "push": False, "room": {
        "thermostats": [{"entity_id": "climate.bad_trv"}]}})
    assert (await client.receive_json())["success"]
    await hass.async_block_till_done()
    mgr = hass.data[DOMAIN]["manager"]
    room = mgr.rooms[area.id]
    await mgr.async_save_settings({
        "notify_quiet_start": "", "notify_quiet_end": "",
        "notify_person_map": {"mobile_app_papa": "person.papa", "mobile_app_mama": "person.mama", "mobile_app_kind": "person.kind"},
        "notify_targets": [
            {"service": "familie", "events": ["mould_risk", "window_long"]},
            {"service": "eltern", "events": ["sensor_problem", "mould_risk", "weekly_report"]},
        ]})
    n = mgr.notifier
    assert n.group_members("familie") == ["mobile_app_papa", "mobile_app_mama", "mobile_app_kind"]
    info = n.info()
    assert info["eltern"]["group"] and info["mobile_app_mama"]["person"] == "person.mama"

    # mould risk: papa (in both groups) once, kind once, mama is away -> queued
    room.mould = SimpleNamespace(level="high")
    await n.async_handle("mould_risk", area.id, {"surface_rh": 84})
    assert len(got["papa"]) == 1 and len(got["kind"]) == 1 and not got["mama"]
    # weekly report goes to everybody in "eltern", also away
    await n.async_handle("weekly_report", None, {"text": "Bericht"})
    assert len(got["mama"]) == 1 and len(got["kind"]) == 1
    # a sensor problem that is fixed before mama comes home is not delivered
    room.health["sensor.x"] = SimpleNamespace(kind="stale")
    await n.async_handle("sensor_problem", area.id, {"entity_id": "sensor.x", "name": "X", "text": "meldet sich nicht"})
    del room.health["sensor.x"]
    # mama arrives -> mould message (still unresolved) is delivered, sensor problem is not
    hass.states.async_set("person.mama", "home")
    await hass.async_block_till_done()
    await n.async_flush()
    titles = [m["title"] for m in got["mama"]]
    assert any("Schimmel" in t for t in titles) and not any("prüfen" in t for t in titles)
    assert "(seit" in got["mama"][-1]["message"]

    # protocol: every message is kept (also after it was deleted on the phone), with who got it when
    log = n.log()
    mould = next(e for e in log if e["kind"] == "mould_risk")
    assert sorted(mould["sent"]) == ["mobile_app_kind", "mobile_app_papa"] and mould["queued"] == ["mobile_app_mama"]
    assert mould["later"][0]["dev"] == "mobile_app_mama" and mould["data"] == {"surface_rh": 84}
    problem = next(e for e in log if e["kind"] == "sensor_problem")
    assert problem["dropped"][0]["dev"] == "mobile_app_mama" and "vorbei" in problem["dropped"][0]["why"]
    await client.send_json({"id": 81, "type": "smartheat/notify/log"})
    res = (await client.receive_json())["result"]
    assert res["items"][0]["kind"] == "sensor_problem" and len(res["items"]) == 3      # newest first

    # window open too long while nobody is home -> everybody gets it
    for p in ("person.papa", "person.mama", "person.kind"):
        hass.states.async_set(p, "not_home")
    before = {k: len(v) for k, v in got.items()}
    await n.async_handle("window_long", area.id, {"minutes": 20})
    assert all(len(got[k]) == before[k] + 1 for k in got)
    assert "push" not in got["papa"][-1]["data"]                        # normal message

    # critical: errors come at once, also in quiet hours and to people away, as critical alert
    await mgr.async_save_settings({
        "notify_quiet_start": "00:00", "notify_quiet_end": "23:59",
        "notify_targets": [{"service": "eltern", "events": ["no_heat", "mould_risk"]}]})
    assert mgr.store.settings["notify_critical"] == ["boiler_error", "boiler_mixer", "boiler_offline", "no_heat"]
    hass.states.async_set("person.papa", "home")
    before = {k: len(v) for k, v in got.items()}
    await n.async_handle("boiler_error", None, {"text": "BM8: 0x5945"})     # "no_heat" group -> eltern
    assert len(got["papa"]) == before["papa"] + 1 and len(got["mama"]) == before["mama"] + 1 and len(got["kind"]) == before["kind"]
    d = got["mama"][-1]["data"]
    assert d["push"]["sound"]["critical"] == 1 and d["channel"] == "alarm_stream" and d["priority"] == "high"
    # a normal message in quiet hours is held back
    room.mould = SimpleNamespace(level="high")
    n._last.clear()
    await n.async_handle("mould_risk", area.id, {"surface_rh": 84})
    assert len(got["papa"]) == before["papa"] + 1
    # critical test from the panel for a group: each phone gets the critical payload
    ws = await ws_factory(hass)
    await ws.send_json({"id": 95, "type": "smartheat/notify/test", "service": "eltern", "critical": True})
    assert (await ws.receive_json())["result"]["ok"]
    assert got["papa"][-1]["data"]["push"]["sound"]["critical"] == 1 and got["mama"][-1]["title"] == "SmartHeat – kritisch"
    # choose in the panel: only boiler errors critical
    await ws.send_json({"id": 96, "type": "smartheat/settings/save", "settings": {"notify_critical": ["boiler_error", "nonsense"]}})
    assert (await ws.receive_json())["success"]
    assert mgr.store.settings["notify_critical"] == ["boiler_error"]


async def test_v08_energy_pv_profiles_assist(hass, setup, freezer):
    area, calls, client, set_state, ws_factory = setup
    reg = er.async_get(hass)
    co2 = reg.async_get_or_create("sensor", "test", "co2", suggested_object_id="bad_co2")
    reg.async_update_entity(co2.entity_id, area_id=area.id)
    hass.states.async_set("sensor.bad_co2", "1300", {"device_class": "carbon_dioxide"})
    hass.states.async_set("sensor.tank1", "1500", {"unit_of_measurement": "L"})
    hass.states.async_set("sensor.tank2", "1500", {"unit_of_measurement": "L"})
    hass.states.async_set("sensor.grid", "3600", {"unit_of_measurement": "W"})
    hass.states.async_set("switch.heizstab", "off")
    hass.states.async_set("climate.klima_bad", "off", {"hvac_modes": ["off", "heat", "cool"], "temperature": 22})
    hass.states.async_set("input_boolean.heizsaison", "off")
    hass.states.async_set("input_select.heizprofil", "Normal", {"options": ["Normal", "Homeoffice"]})
    switched, notes = [], []

    async def _sw(call):
        switched.append((call.service, call.data["entity_id"]))
        eid = call.data["entity_id"]
        hass.states.async_set(eid, "on" if call.service == "turn_on" else "off")

    async def _ac(call):
        st = hass.states.get("climate.klima_bad")
        attrs = dict(st.attributes)
        if call.service == "set_hvac_mode":
            hass.states.async_set("climate.klima_bad", call.data["hvac_mode"], attrs)
        else:
            attrs["temperature"] = call.data["temperature"]
            hass.states.async_set("climate.klima_bad", st.state, attrs)

    async def _notify(call):
        notes.append(dict(call.data))

    hass.services.async_register("homeassistant", "turn_on", _sw)
    hass.services.async_register("homeassistant", "turn_off", _sw)
    hass.services.async_register("notify", "mobile_app_x", _notify)
    mgr = hass.data[DOMAIN]["manager"]
    sched = {d: [{"start": "00:00", "temp": 21.0}] for d in ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]}
    ho = {d: [{"start": "00:00", "temp": 22.5}] for d in ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]}
    await client.send_json({"id": 90, "type": "smartheat/room/save", "area_id": area.id, "push": False, "room": {
        "thermostats": [{"entity_id": "climate.bad_trv"}], "schedule": sched, "profiles": {"Homeoffice": ho},
        "ac_entity": "climate.klima_bad", "ac_power": 900}})
    assert (await client.receive_json())["success"]
    await hass.async_block_till_done()
    room = mgr.rooms[area.id]
    # climate service calls on the AC go through the real climate integration – route them
    orig = room.manager.pv._call

    async def _pv_call(domain, service, data):
        if domain == "climate":
            return await _ac(ServiceCall(hass, domain, service, data))
        return await orig(domain, service, data)

    room.manager.pv._call = _pv_call
    await mgr.async_save_settings({
        "oil_entities": ["sensor.tank1", "sensor.tank2"], "oil_price": 1.1, "oil_warn_litres": 2980,
        "rod_entity": "switch.heizstab", "rod_power": 3000, "pv_enabled": True, "pv_grid_entity": "sensor.grid",
        "pv_min_on": 1, "season_entity": "input_boolean.heizsaison", "valve_exercise_time": "00:00",
        "profiles": ["Normal", "Homeoffice"], "profile_entity": "input_select.heizprofil",
        "notify_targets": [{"service": "mobile_app_x", "events": ["oil_low", "weekly_report"]}],
        "weekly_report_day": ["mon", "tue", "wed", "thu", "fri", "sat", "sun"][dt_util.now().weekday()],
        "weekly_report_time": "00:00", "notify_quiet_start": "", "notify_quiet_end": "", "notify_presence": False})

    async def tick(n=1):
        for _ in range(n):
            freezer.tick(timedelta(minutes=1))
            async_fire_time_changed(hass)
            await hass.async_block_till_done()

    # minute tick: automatic valve exercise (out of season, overdue) + weekly report  (regression v0.5)
    await tick(1)
    assert mgr.store.runtime.get("exercise", {}).get("reason") == "auto"
    assert any(n["title"] == "Heizung – Wochenbericht" for n in notes)
    # CO2 1300 ppm -> ventilation recommended even without humidity sensor
    assert room.advice.recommended and "CO₂" in room.advice.reason

    # PV: 3600 W export -> heating rod on after delay
    await tick(5)
    assert ("turn_on", "switch.heizstab") in switched
    # rod draws 3000 W -> export 600; more sun: 1300 W export -> AC heats with PV, radiator lowered
    hass.states.async_set("sensor.grid", "1300", {"unit_of_measurement": "W"})
    await tick(5)
    assert hass.states.get("climate.klima_bad").state == "heat"
    assert room.status()["pv_ac"]
    # season off, so the room is off anyway; switch season on to see the PV reduction
    hass.states.async_set("input_boolean.heizsaison", "on")
    await tick(1)
    assert room.decision.reason == "pv" and room.decision.temp == 19.0     # 21 - 2

    # profile via input_select -> Homeoffice schedule
    hass.states.async_set("input_select.heizprofil", "Homeoffice", {"options": ["Normal", "Homeoffice"]})
    await hass.async_block_till_done()
    assert room.scheduled.temp == 22.5

    # oil: consumption, low warning
    hass.states.async_set("sensor.tank1", "1480", {"unit_of_measurement": "L"})
    await tick(1)
    st = mgr.energy.status()
    assert st["level"] == 2980 and st["today"] == 20 and st["month_cost"] == 22.0
    assert st["tank_litres"] is None and st["fill_pct"] is None and st["refill_litres"] is None
    assert any("Heizöl" in n["title"] for n in notes)
    # tank size: share filled and what can be ordered (up to 95 %)
    await mgr.async_save_settings({"oil_tank_litres": 5000})
    st = mgr.energy.status()
    assert st["fill_pct"] == 59.6 and st["refill_litres"] == 1770 and st["refill_cost"] == round(1770 * 1.1)
    assert hass.states.get("sensor.smartheat_house_oil_consumption").state == "20.0"

    # export / import round trip
    client = await ws_factory(hass)
    await client.send_json({"id": 91, "type": "smartheat/export"})
    exp = (await client.receive_json())["result"]
    assert exp["rooms"][area.id]["ac_entity"] == "climate.klima_bad"
    await client.send_json({"id": 92, "type": "smartheat/import", "data": exp})
    assert (await client.receive_json())["success"]

    # Assist intent
    from homeassistant.helpers import intent
    resp = await intent.async_handle(hass, "test", "SmartHeatTemperature", {"area": {"value": area.id}})
    assert "Bad" in resp.speech["plain"]["speech"]


async def test_storage_tank(hass, setup, freezer):
    area, calls, client, set_state, ws_factory = setup
    mgr = hass.data[DOMAIN]["manager"]
    notes = []

    async def _notify(call):
        notes.append(dict(call.data))

    hass.services.async_register("notify", "mobile_app_x", _notify)
    hass.states.async_set("sensor.speicher_oben", "58", {"unit_of_measurement": "°C"})
    hass.states.async_set("sensor.speicher_unten", "40", {"unit_of_measurement": "°C"})
    hass.states.async_set("switch.heizstab", "off")
    await mgr.async_save_settings({
        "storage_top_entity": "sensor.speicher_oben", "storage_bottom_entity": "sensor.speicher_unten",
        "storage_volume": 200, "storage_type": "dhw", "rod_entity": "switch.heizstab", "rod_max_temp": 55,
        "notify_targets": [{"service": "mobile_app_x", "events": ["hot_water_low"]}],
        "notify_quiet_start": "", "notify_quiet_end": "", "notify_presence": False})
    st = mgr.storage
    # never been at 60 °C -> legionella due -> rod may heat to 62 instead of 55
    assert st.legionella_due() and st.rod_allowed()
    assert mgr.house_status()["storage"]["kwh"] == round(200 * 1.163 * 39 / 1000, 1)
    hass.states.async_set("sensor.speicher_oben", "61", {"unit_of_measurement": "°C"})
    async def tick(n=1):
        for _ in range(n):
            freezer.tick(timedelta(minutes=1))
            async_fire_time_changed(hass)
            await hass.async_block_till_done()
    await tick()
    assert not st.legionella_due()
    hass.states.async_set("sensor.speicher_unten", "52", {"unit_of_measurement": "°C"})
    await tick()
    assert not st.rod_allowed()                     # mean 56.5 >= 55
    # boiler heats the tank while the rod is off -> detected
    for i, (top, bottom) in enumerate([(50, 30), (50, 30), (51, 31), (52, 33), (53, 34)]):
        hass.states.async_set("sensor.speicher_oben", str(top), {"unit_of_measurement": "°C"})
        hass.states.async_set("sensor.speicher_unten", str(bottom), {"unit_of_measurement": "°C"})
        await tick(3)
    assert mgr.house_status()["storage"]["charging"]
    assert mgr.house_status()["storage"]["boiler_min_today"] > 0
    # hot water low
    hass.states.async_set("sensor.speicher_oben", "41", {"unit_of_measurement": "°C"})
    await tick()
    assert any("Warmwasser" in n["title"] for n in notes)


async def test_buffer_with_exchanger_and_wood_stove(hass, setup, freezer):
    """Olymp HS220: buffer + hot water exchanger, wood stove with pump next to it."""
    # fixed time of day (10:00 local, next day): daily counters must not roll over mid-test
    _t = dt_util.now() + timedelta(days=1)
    freezer.move_to(dt_util.as_utc(_t.replace(hour=10, minute=0, second=0, microsecond=0)))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    mgr = hass.data[DOMAIN]["manager"]
    hass.states.async_set("sensor.speicher_oben", "50", {"unit_of_measurement": "°C"})
    hass.states.async_set("sensor.speicher_unten", "30", {"unit_of_measurement": "°C"})
    hass.states.async_set("sensor.holzofen_pumpe", "0", {"unit_of_measurement": "W", "device_class": "power"})
    await mgr.async_save_settings({
        "storage_top_entity": "sensor.speicher_oben", "storage_bottom_entity": "sensor.speicher_unten",
        "wood_entity": "sensor.holzofen_pumpe", "notify_presence": False})
    st = mgr.storage
    assert mgr.store.settings["storage_type"] == "combi" and mgr.store.settings["storage_volume"] == 220
    assert not st.legionella_due()          # drinking water only flows through the exchanger
    assert st.has_hot_water and not st.wood_active()
    hass.states.async_set("sensor.holzofen_pumpe", "45", {"unit_of_measurement": "W", "device_class": "power"})

    async def tick(n=1):
        for _ in range(n):
            freezer.tick(timedelta(minutes=1))
            async_fire_time_changed(hass)
            await hass.async_block_till_done()
    for top, bottom in [(50, 30), (51, 31), (52, 33), (53, 34), (55, 36)]:
        hass.states.async_set("sensor.speicher_oben", str(top), {"unit_of_measurement": "°C"})
        hass.states.async_set("sensor.speicher_unten", str(bottom), {"unit_of_measurement": "°C"})
        await tick(3)
    s = mgr.house_status()["storage"]
    assert s["wood_on"] and s["wood_min_today"] >= 15
    assert s["boiler_min_today"] == 0       # charging is credited to the wood stove, not oil
    # a flow temperature sensor works as well
    hass.states.async_set("sensor.holzofen_pumpe", "35", {"unit_of_measurement": "°C", "device_class": "temperature"})
    assert not st.wood_active()


async def test_rain_window_and_season_hint(hass, setup, freezer):
    area, calls, client, set_state, ws_factory = setup
    mgr = hass.data[DOMAIN]["manager"]
    notes = []

    async def _notify(call):
        notes.append(dict(call.data))

    hass.services.async_register("notify", "mobile_app_x", _notify)
    hass.states.async_set("input_boolean.heizsaison", "off")
    hass.states.async_set("weather.home", "cloudy", {"temperature": 4.0, "humidity": 80})
    await client.send_json({"id": 30, "type": "smartheat/room/save", "area_id": area.id, "push": False, "room": {
        "thermostats": [{"entity_id": "climate.bad_trv"}], "windows": ["binary_sensor.bad_fenster"]}})
    assert (await client.receive_json())["success"]
    await mgr.async_save_settings({
        "weather_entity": "weather.home", "season_entity": "input_boolean.heizsaison",
        "notify_targets": [{"service": "mobile_app_x", "events": ["rain_window", "season_hint"]}],
        "notify_quiet_start": "", "notify_quiet_end": "", "notify_presence": False})

    async def tick(n=1):
        for _ in range(n):
            freezer.tick(timedelta(minutes=1))
            async_fire_time_changed(hass)
            await hass.async_block_till_done()

    # rain + open window -> one push, again only after closing/reopening
    hass.states.async_set("binary_sensor.bad_fenster", "on", {"device_class": "window"})
    await tick()
    assert not any("regnet" in n["title"] for n in notes)
    hass.states.async_set("weather.home", "rainy", {"temperature": 4.0, "humidity": 95})
    await tick(3)
    assert sum("regnet" in n["title"] for n in notes) == 1
    assert mgr.house_status()["rain_rooms"] == [area.id]
    hass.states.async_set("binary_sensor.bad_fenster", "off", {"device_class": "window"})
    await hass.async_block_till_done()
    await tick()
    assert mgr.house_status()["rain_rooms"] == []

    # cold days ahead while the heating season is off -> suggestion
    from homeassistant.util import dt as dt_util2
    today = dt_util2.now().date()
    mgr.daily_forecast = [{"datetime": (today + timedelta(days=i)).isoformat() + "T12:00:00",
                           "temperature": 7, "templow": -1} for i in range(4)]
    mgr.update_outlook(dt_util2.now())
    await hass.async_block_till_done()
    assert mgr.house_status()["season_advice"] == "start"
    assert any(n.get("title") == "Heizsaison einschalten?" for n in notes), notes
    hass.states.async_set("input_boolean.heizsaison", "on")
    mgr.update_outlook(dt_util2.now())
    assert mgr.house_status()["season_advice"] is None


async def test_house_entities_exist_right_after_start(hass, setup):
    """Regression (v0.8): house status crashed before the first minute tick."""
    for eid in ("sensor.smartheat_house_heating_minutes", "sensor.smartheat_house_outdoor_temperature",
                "sensor.smartheat_house_pv_heat_energy", "sensor.smartheat_house_oil_consumption"):
        assert hass.states.get(eid) is not None, eid
    mgr = hass.data[DOMAIN]["manager"]
    assert mgr.house_status()["energy"]["today"] == 0


async def test_no_false_manual_and_stable_presence(hass, setup, freezer):
    """Reported problems: thermostats on 'Hand' after coming home, 'Zurück zum Plan'
    without effect, away/returning messages again and again."""
    area, calls, client, set_state, ws_factory = setup
    mgr = hass.data[DOMAIN]["manager"]
    notes = []

    async def _notify(call):
        notes.append(dict(call.data))

    hass.services.async_register("notify", "mobile_app_max", _notify)
    hass.states.async_set("zone.home", "0", {"latitude": 48.0, "longitude": 11.0, "radius": 100})
    hass.states.async_set("person.max", "home", {"latitude": 48.0, "longitude": 11.0, "gps_accuracy": 20})
    await mgr.async_save_settings({
        "presence_enabled": True, "away_delay": 1, "away_temp": 16, "return_enabled": True,
        "notify_targets": [{"service": "notify.mobile_app_max", "name": "Max", "events": ["away", "returning"]}],
        "notify_quiet_start": "", "notify_quiet_end": "", "notify_presence": False})
    # Aqara with on-device backup: one daily profile, 18 °C from 0:00 to 6:00 ...
    sched = {d: [{"start": "00:00", "temp": 18.0}, {"start": "06:00", "temp": 21.0}, {"start": "12:00", "temp": 21.5},
                 {"start": "18:00", "temp": 21.0}] for d in ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]}
    sched["sun"] = [{"start": "00:00", "temp": 21.0}]          # ... but Sunday is warm all day in SmartHeat
    await client.send_json({"id": 50, "type": "smartheat/room/save", "area_id": area.id, "push": False, "room": {
        "thermostats": [{"entity_id": "climate.bad_trv", "kind": "aqara_e1", "z2m_name": "Bad E1", "device_backup": True}],
        "schedule": sched}})
    assert (await client.receive_json())["success"]
    room = mgr.rooms[area.id]

    async def tick(minutes=1):
        for _ in range(minutes):
            freezer.tick(timedelta(minutes=1))
            async_fire_time_changed(hass)
            await hass.async_block_till_done()

    # 1) a late report of the away temperature after coming home is no manual change
    hass.states.async_set("person.max", "not_home", {"latitude": 48.3, "longitude": 11.0, "gps_accuracy": 20})
    await tick(3)
    assert mgr.presence == "away"
    away_t = hass.states.get("climate.bad_trv").attributes["temperature"]
    assert away_t == 16
    hass.states.async_set("person.max", "home", {"latitude": 48.0, "longitude": 11.0, "gps_accuracy": 20})
    await tick(2)
    plan_t = room.decision.temp
    assert mgr.presence == "home" and hass.states.get("climate.bad_trv").attributes["temperature"] == plan_t
    set_state("heat", 16.0)                        # Zigbee report arriving minutes late
    await hass.async_block_till_done()
    await tick()
    assert room.override is None
    assert hass.states.get("climate.bad_trv").attributes["temperature"] == plan_t   # re-asserted

    # 2) the device's own backup schedule switching is no manual change either
    from custom_components.smartheat.device_schedule import device_schedule_temps
    payload = room.device_schedule_payloads()[0]["payload"]
    await tick(25)                                   # outside the echo window
    local = dt_util.as_local(dt_util.now())
    plan_t = room.decision.temp
    dev_t = sorted(device_schedule_temps("aqara_e1", payload, local.weekday(), local.hour * 60 + local.minute))[0]
    if abs(dev_t - plan_t) > 0.05 and abs(dev_t - 16.0) > 0.05:  # not the away value (echo)
        set_state("heat", dev_t)
        await hass.async_block_till_done()
        assert room.override is None

    # 3) a real turn of the knob is still detected, and "back to plan" works
    await tick(25)
    set_state("heat", 23.5)
    await hass.async_block_till_done()
    assert room.override and room.override["temp"] == 23.5 and room.override["source"] == "device"
    await room.async_clear_override()           # what the "Zurück zum Plan" button calls
    await hass.async_block_till_done()
    plan_t = room.decision.temp                  # the plan may have moved on in the meantime
    assert room.override is None and hass.states.get("climate.bad_trv").attributes["temperature"] == plan_t
    set_state("heat", 23.5)                        # old value reported once more
    await hass.async_block_till_done()
    await tick()
    assert room.override is None and hass.states.get("climate.bad_trv").attributes["temperature"] == plan_t

    # 4) phone at home, but the tracker says "not_home" (sleeping phone) -> still home
    notes.clear()
    hass.states.async_set("person.max", "not_home", {"latitude": 48.0004, "longitude": 11.0, "gps_accuracy": 30})
    await tick(5)
    assert mgr.presence == "home" and not notes

    # 5) really away, GPS wobbling a few hundred metres -> no "Willkommen zurück", one "away" only
    fired = []
    orig = mgr.async_fire_event
    mgr.async_fire_event = lambda kind, area_id, **kw: (fired.append(kind), orig(kind, area_id, **kw))[1]
    for i, lat in enumerate([48.05, 48.047, 48.052, 48.046, 48.051, 48.048, 48.05, 48.046] * 3):
        hass.states.async_set("person.max", "not_home", {"latitude": lat, "longitude": 11.0, "gps_accuracy": 40})
        await tick(4)
    assert mgr.presence == "away"
    assert fired.count("away") == 1 and "returning" not in fired, fired

    # 6) a value changed on the device while nobody was home is dropped on arrival
    await tick(25)
    set_state("heat", 19.0)
    await hass.async_block_till_done()
    assert room.override and room.override["while_away"]
    hass.states.async_set("person.max", "home", {"latitude": 48.0, "longitude": 11.0, "gps_accuracy": 20})
    await tick()
    assert room.override is None
    log = mgr.house_status()["presence_log"]
    assert [e["state"] for e in log][-2:] == ["away", "home"]


async def test_overshoot_brake_drop_dismiss_max_temp(hass, setup, freezer):
    """WC on 21.5 °C reached 22 °C: learn the after-heating and close earlier."""
    area, calls, client, set_state, ws_factory = setup
    mgr = hass.data[DOMAIN]["manager"]
    reg = er.async_get(hass)
    t = reg.async_get_or_create("sensor", "test", "wc_temp", suggested_object_id="wc_raumtemp")
    reg.async_update_entity(t.entity_id, area_id=area.id)
    hass.states.async_set("sensor.wc_raumtemp", "20.0", {"device_class": "temperature", "unit_of_measurement": "°C"})
    flat = {d: [{"start": "00:00", "temp": 21.5}] for d in ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]}
    await client.send_json({"id": 60, "type": "smartheat/room/save", "area_id": area.id, "push": False, "room": {
        "thermostats": [{"entity_id": "climate.bad_trv"}], "schedule": flat, "window_drop_detect": True,
        "night_setback": {"enabled": False}}})
    assert (await client.receive_json())["success"]
    room = mgr.rooms[area.id]

    def room_temp(t):
        hass.states.async_set("sensor.wc_raumtemp", str(t), {"device_class": "temperature", "unit_of_measurement": "°C"})

    async def tick(minutes=1):
        for _ in range(minutes):
            freezer.tick(timedelta(minutes=1))
            async_fire_time_changed(hass)
            await hass.async_block_till_done()

    sent = lambda: hass.states.get("climate.bad_trv").attributes["temperature"]  # noqa: E731
    # first cycle: default lead 0.2 -> closes at 21.3, the room still climbs to 22.0
    for t in (20.5, 20.9, 21.2):
        room_temp(t)
        await tick(5)
    assert sent() == 21.5 and not room.status()["overshoot"]["braking"]
    room_temp(21.3)
    await tick()
    assert room.status()["overshoot"]["braking"] and sent() == 20.0       # valve closed early
    assert mgr.house_status() is not None
    for t in (21.5, 21.8, 22.0, 22.0, 21.9, 21.6, 21.3):
        room_temp(t)
        await tick(10)
    # cooled down -> valve opens again at the normal target, the cycle is learned
    room_temp(20.5)
    await tick()
    assert not room.status()["overshoot"]["braking"] and sent() == 21.5
    ov = room.status()["overshoot"]
    assert ov["cycles"] == 1 and abs(ov["lead"] - 0.7) < 0.01, ov
    assert ov["over_minutes_7d"] >= 10
    # next time it closes 0.7 °C before the target already
    room_temp(20.8)
    await tick()
    assert room.status()["overshoot"]["braking"]

    # per room switched off -> plain target
    from custom_components.smartheat.websocket import _clean_room
    cfg = _clean_room(hass, area.id, dict(room.cfg, overshoot_protect=False, max_temp=21.0))
    room = await mgr.async_save_room(area.id, cfg, push_schedule=False)
    await tick()
    assert not room.status()["overshoot"]["braking"]
    # maximum temperature caps manual changes and boost
    await room.async_boost(25, 30)
    assert room.decision.temp == 21.0 and sent() == 21.0

    # "Fenster offen?" by temperature drop -> confirm "no window" and keep heating
    await room.async_clear_override()
    room_temp(21.0)
    await tick(3)
    room_temp(19.0)
    await tick()
    assert room.drop_active() and room.decision.reason == "window"
    await room.async_dismiss_drop()
    assert not room.drop_active() and room.decision.reason != "window"
    room_temp(17.0)                                   # falls again within 2 h: no new pause
    await tick()
    assert not room.drop_active()


async def test_tado_cloud_budget_and_schedule_fallback(hass, setup, freezer):
    """tado V1/V2 (cloud): few commands per day, tado's own schedule is no manual change."""
    area, calls, client, set_state, ws_factory = setup
    mgr = hass.data[DOMAIN]["manager"]
    from custom_components.smartheat.websocket import _clean_room
    flat = {d: [{"start": "00:00", "temp": 21.0}] for d in ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]}
    await mgr.async_save_settings({"tado_daily_writes": 10, "cloud_min_interval": 0})
    cfg = _clean_room(hass, area.id, {"thermostats": [{"entity_id": "climate.bad_trv", "kind": "tado"}],
                                      "schedule": flat, "night_setback": {"enabled": False}})
    room = await mgr.async_save_room(area.id, cfg, push_schedule=False)
    await hass.async_block_till_done()
    assert hass.states.get("climate.bad_trv").attributes["temperature"] == 21.0
    st = mgr.house_status()["tado"]
    assert st["thermostats"] == 1 and st["writes_today"] >= 1 and st["budget"] == 10

    # tado's overlay ended: back on its app schedule (hvac "auto") -> re-asserted, no override
    hass.states.async_set("climate.bad_trv", "auto", {**hass.states.get("climate.bad_trv").attributes, "temperature": 18.0})
    await hass.async_block_till_done()
    await hass.async_block_till_done()
    assert room.override is None
    assert hass.states.get("climate.bad_trv").attributes["temperature"] == 21.0

    # budget used up: small corrections are skipped, big ones still go out (reserve)
    mgr._tado_day()["n"] = 8
    assert not mgr.tado_budget_allows(False, 1)
    assert mgr.tado_budget_allows(True, 2)
    mgr._tado_day()["n"] = 13
    assert not mgr.tado_budget_allows(True, 1)
    assert mgr.house_status()["tado"]["limited"]

    # with Auto-Assist the limit is generous
    await mgr.async_save_settings({"tado_auto_assist": True})
    assert mgr.tado_budget() == 2000 and mgr.tado_budget_allows(False, 1)


async def test_linked_rooms_and_base_heat(hass, setup, freezer):
    """Hall (front door) open to the bathroom here; bathroom with floor heating."""
    area, calls, client, set_state, ws_factory = setup
    mgr = hass.data[DOMAIN]["manager"]
    from custom_components.smartheat.websocket import _clean_room
    hall = ar.async_get(hass).async_create("Vorraum")
    reg = er.async_get(hass)
    door = reg.async_get_or_create("binary_sensor", "test", "door1", suggested_object_id="haustuer")
    reg.async_update_entity(door.entity_id, area_id=hall.id)
    hass.states.async_set("binary_sensor.haustuer", "off", {"device_class": "door"})
    t = reg.async_get_or_create("sensor", "test", "bad_t", suggested_object_id="bad_raum")
    reg.async_update_entity(t.entity_id, area_id=area.id)
    hass.states.async_set("sensor.bad_raum", "21.0", {"device_class": "temperature", "unit_of_measurement": "°C"})
    flat = {d: [{"start": "00:00", "temp": 19.0}] for d in ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]}
    room = await mgr.async_save_room(area.id, _clean_room(hass, area.id, {
        "thermostats": [{"entity_id": "climate.bad_trv"}], "schedule": flat, "base_heat": True,
        "night_setback": {"enabled": False}}), push_schedule=False)
    await mgr.async_save_room(hall.id, _clean_room(hass, hall.id, {"thermostats": [], "schedule": flat}), push_schedule=False)
    await mgr.async_save_settings({"room_links": [{"a": hall.id, "b": area.id, "kind": "open"}], "window_open_delay": 1})
    assert mgr.house_status()["links"][0]["share_windows"]

    async def tick(minutes=1):
        for _ in range(minutes):
            freezer.tick(timedelta(minutes=1))
            async_fire_time_changed(hass)
            await hass.async_block_till_done()

    # front door open in the hall -> after the delay the bathroom pauses too
    hass.states.async_set("binary_sensor.haustuer", "on", {"device_class": "door"})
    await hass.async_block_till_done()
    await tick(2)
    assert room.decision.reason == "window" and room.status()["window_from"] == hall.id
    assert hass.states.get("climate.bad_trv").state == "off"
    hass.states.async_set("binary_sensor.haustuer", "off", {"device_class": "door"})
    await hass.async_block_till_done()
    await tick(3)
    assert room.decision.reason != "window" and room.status()["window_from"] is None

    # floor heating keeps 21 °C although the plan says 19 °C: learned, plan temps below are flagged
    await tick(60 + 180)
    bh = room.status()["base_heat"]
    assert bh["learned"] and abs(bh["temp"] - 21.0) < 0.05 and bh["useless_temps"] == [19.0]


async def test_return_cancelled_when_driving_away(hass, setup, freezer):
    area, calls, client, set_state, ws_factory = setup
    mgr = hass.data[DOMAIN]["manager"]
    hass.states.async_set("zone.home", "0", {"latitude": 48.0, "longitude": 11.0, "radius": 100})
    hass.states.async_set("person.sina", "not_home", {"latitude": 48.15, "longitude": 11.0, "gps_accuracy": 20})
    await mgr.async_save_settings({"presence_enabled": True, "presence_persons": ["person.sina"], "away_delay": 1,
                                   "return_enabled": True, "return_near_km": 1.0})

    async def tick(minutes=1):
        for _ in range(minutes):
            freezer.tick(timedelta(minutes=1))
            async_fire_time_changed(hass)
            await hass.async_block_till_done()

    await tick(3)
    assert mgr.presence == "away"
    # 16.7 km -> 4.4 km steadily: predicted return (arrival before the house is warm)
    for lat in (48.15, 48.135, 48.12, 48.105, 48.09, 48.075, 48.06, 48.05, 48.04):
        hass.states.async_set("person.sina", "not_home", {"latitude": lat, "longitude": 11.0, "gps_accuracy": 20})
        await tick(2)
    assert mgr.presence == "returning"
    # ... but she turns off to the next delivery
    for lat in (48.05, 48.065, 48.08):
        hass.states.async_set("person.sina", "not_home", {"latitude": lat, "longitude": 11.0, "gps_accuracy": 20})
        await tick(2)
    assert mgr.presence == "away"
    assert mgr.house_status()["presence_log"][-1]["detail"].startswith("Heimweg abgebrochen")
    # marked as "drives around for work": the same approach is ignored
    await mgr.async_save_settings({"return_distance_only": ["person.sina"]})
    for lat in (48.15, 48.135, 48.12, 48.105, 48.09, 48.08, 48.07):
        hass.states.async_set("person.sina", "not_home", {"latitude": lat, "longitude": 11.0, "gps_accuracy": 20})
        await tick(2)
    assert mgr.presence == "away"


async def test_no_confusing_mismatch_warning(hass, setup, freezer):
    """'Thermostat steht auf 13,0 °C statt 13,0 °C' – Sonoff in 'heat' instead of 'auto'."""
    area, calls, client, set_state, ws_factory = setup
    mgr = hass.data[DOMAIN]["manager"]
    from custom_components.smartheat.websocket import _clean_room
    flat = {d: [{"start": "00:00", "temp": 14.0}] for d in ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]}
    room = await mgr.async_save_room(area.id, _clean_room(hass, area.id, {
        "thermostats": [{"entity_id": "climate.bad_trv", "kind": "sonoff_trvzb", "z2m_name": "Werkstatt TRV",
                         "device_backup": True}], "schedule": flat, "night_setback": {"enabled": False},
        "overshoot_protect": False}), push_schedule=False)
    await hass.async_block_till_done()
    assert hass.states.get("climate.bad_trv").state == "auto"

    async def tick(minutes=1):
        for _ in range(minutes):
            freezer.tick(timedelta(minutes=1))
            async_fire_time_changed(hass)
            await hass.async_block_till_done()

    # the device keeps switching itself to "heat" with the right temperature
    for _ in range(6):
        set_state("heat", 14.0)
        await hass.async_block_till_done()
        await tick(16)
        set_state("heat", 14.0)
        await hass.async_block_till_done()
    texts = [t.get("mismatch") for t in room.status()["thermostats"]]
    assert not any(texts), texts
    ts = room.tstates["climate.bad_trv"]
    assert ts.auto_tries >= 3          # gave up insisting on "auto"
    n = len(calls)
    await tick(30)
    assert not [c for c in calls[n:] if c.get("hvac_mode") == "auto"]


async def test_diagnostics_and_room_log(hass, setup, freezer):
    area, calls, client, set_state, ws_factory = setup
    from custom_components.smartheat.diagnostics import async_get_config_entry_diagnostics
    from custom_components.smartheat.websocket import _clean_room
    mgr = hass.data[DOMAIN]["manager"]
    await mgr.async_save_room(area.id, _clean_room(hass, area.id, {"thermostats": [{"entity_id": "climate.bad_trv"}]}),
                              push_schedule=False)
    await hass.async_block_till_done()
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    data = await async_get_config_entry_diagnostics(hass, entry)
    assert area.id in data["rooms"] and data["rooms"][area.id]["log"]
    assert "persons" not in data["house"]


async def test_guest_mode_notification_buttons_cost_split(hass, setup, freezer):
    area, calls, client, set_state, ws_factory = setup
    mgr = hass.data[DOMAIN]["manager"]
    from custom_components.smartheat.websocket import _clean_room
    notes = []

    async def _notify(call):
        notes.append(dict(call.data))

    hass.services.async_register("notify", "mobile_app_handy", _notify)
    hass.states.async_set("zone.home", "0", {"latitude": 48.0, "longitude": 11.0, "radius": 100})
    hass.states.async_set("person.max", "not_home", {"latitude": 48.3, "longitude": 11.0, "gps_accuracy": 20})
    room = await mgr.async_save_room(area.id, _clean_room(hass, area.id, {"thermostats": [{"entity_id": "climate.bad_trv"}],
                                                                          "window_drop_detect": True}), push_schedule=False)
    await mgr.async_save_settings({"presence_enabled": True, "away_delay": 1,
                                   "notify_targets": [{"service": "mobile_app_handy", "events": ["away", "window_drop"]}],
                                   "notify_quiet_start": "", "notify_quiet_end": "", "notify_presence": False})

    async def tick(minutes=1):
        for _ in range(minutes):
            freezer.tick(timedelta(minutes=1))
            async_fire_time_changed(hass)
            await hass.async_block_till_done()

    await tick(3)
    assert mgr.presence == "away"
    away = [n for n in notes if n.get("title") == "Niemand zu Hause"]
    assert away and away[0]["data"]["actions"][0]["action"] == "SMARTHEAT|guest|-"
    # "Doch jemand da" pressed on the phone -> guest mode until tomorrow 8:00
    hass.bus.async_fire("mobile_app_notification_action", {"action": "SMARTHEAT|guest|-"})
    await hass.async_block_till_done()
    assert mgr.presence == "home" and mgr.house_status()["guest_until"]
    assert room.decision.reason != "away"
    await mgr.async_set_guest(0)
    await tick(2)
    assert mgr.presence == "away"

    # "Kein Fenster offen" button
    room._drop_until = dt_util.now() + timedelta(minutes=30)
    hass.bus.async_fire("mobile_app_notification_action", {"action": f"SMARTHEAT|nodrop|{area.id}"})
    await hass.async_block_till_done()
    assert not room.drop_active()

    split = mgr.cost_split(7)
    assert split["rooms"][0]["area_id"] == area.id and split["days"] == 7


async def test_ac_unit_support_cheaper_cool_manual(hass, setup, freezer):
    """Midea/Kaysun: whole degrees, own sensor under the ceiling, beeps on every command."""
    area, calls, client, set_state, ws_factory = setup
    # fixed time of day (10:00 local, next day): daily counters must not roll over mid-test
    _t = dt_util.now() + timedelta(days=1)
    freezer.move_to(dt_util.as_utc(_t.replace(hour=10, minute=0, second=0, microsecond=0)))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    mgr = hass.data[DOMAIN]["manager"]
    from homeassistant.helpers import device_registry as dr
    from custom_components.smartheat.websocket import _clean_room
    from custom_components.smartheat.ac_control import normalize_units
    reg = er.async_get(hass)
    t = reg.async_get_or_create("sensor", "test", "eg_t", suggested_object_id="eg_raum")
    reg.async_update_entity(t.entity_id, area_id=area.id)
    # AC device with its beep switch
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    dev = dr.async_get(hass).async_get_or_create(config_entry_id=entry.entry_id, identifiers={("midea", "ac1")})
    reg.async_get_or_create("climate", "midea", "ac1", suggested_object_id="klima_eg", device_id=dev.id)
    reg.async_get_or_create("switch", "midea", "ac1_beep", suggested_object_id="klima_eg_signalton", device_id=dev.id,
                            original_name="Signalton")

    def room_temp(v):
        hass.states.async_set("sensor.eg_raum", str(v), {"device_class": "temperature", "unit_of_measurement": "°C"})

    ac = {"state": "off", "temperature": 22.0, "current": 24.0}
    ac_calls = []

    def ac_state():
        hass.states.async_set("climate.klima_eg", ac["state"], {
            "hvac_modes": ["off", "heat", "cool", "fan_only"], "temperature": ac["temperature"],
            "current_temperature": ac["current"], "target_temp_step": 1, "min_temp": 17, "max_temp": 30,
            "friendly_name": "Klima EG"})

    async def ac_svc(call):
        ac_calls.append((call.service, dict(call.data)))
        if call.service == "set_hvac_mode":
            ac["state"] = call.data["hvac_mode"]
            if call.data["hvac_mode"] != "off":
                hass.states.async_set("switch.klima_eg_signalton", "on")   # beep comes back with power
        else:
            ac["temperature"] = round(call.data["temperature"])            # the device rounds
        ac_state()

    async def sw_off(call):
        hass.states.async_set("switch.klima_eg_signalton", "off")

    hass.services.async_register("climate", "set_hvac_mode", ac_svc)
    hass.services.async_register("climate", "set_temperature", ac_svc)
    hass.services.async_register("switch", "turn_off", sw_off)
    hass.states.async_set("switch.klima_eg_signalton", "on")
    ac_state()
    room_temp(19.0)
    flat = {d: [{"start": "00:00", "temp": 21.0}] for d in ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]}
    room = await mgr.async_save_room(area.id, _clean_room(hass, area.id, {
        "thermostats": [{"entity_id": "climate.bad_trv"}], "schedule": flat, "night_setback": {"enabled": False},
        "overshoot_protect": False}), push_schedule=False)
    await mgr.async_save_settings({"ac_units": normalize_units([{"entity": "climate.klima_eg", "name": "Klima EG",
                                                                 "rooms": [area.id], "heat_mode": "support"}]),
                                   "ac_support_minutes": 10, "presence_enabled": False})

    async def tick(minutes=1):
        for _ in range(minutes):
            freezer.tick(timedelta(minutes=1))
            async_fire_time_changed(hass)
            await hass.async_block_till_done()

    # 2 °C below target: after 10 min the AC helps
    await tick(5)
    assert ac["state"] == "off"
    await tick(7)
    assert ac["state"] == "heat"
    # its sensor reads 5 °C more than the rooms (24 vs 19) -> set point 21 + 5 = 26, else it would idle
    assert ac["temperature"] == 26
    assert hass.states.get("switch.klima_eg_signalton").state == "off"          # beep switched off again
    assert room.status()["ac_unit"]["reason"] == "support"
    # device rounded / reports whole degrees: no "von Hand", and no stream of commands
    n = len(ac_calls)
    await tick(20)
    assert len(ac_calls) == n, ac_calls[n:]
    assert mgr.house_status()["ac"]["units"][0]["reason"] == "support"
    # warm enough -> off, but only after the minimum run time (30 min)
    room_temp(20.9)
    await tick()
    assert ac["state"] == "heat"                                                 # ran only ~21 min so far
    await tick(10)
    assert ac["state"] == "off"
    # ... and not on again right away
    room_temp(19.0)
    await tick(15)
    assert ac["state"] == "off"

    # reported case: rooms warmer than target -> "cheaper" must NOT switch it on
    hass.states.async_set("sensor.aussen", "10", {"device_class": "temperature", "unit_of_measurement": "°C"})
    await mgr.async_save_settings({"ac_units": normalize_units([{"entity": "climate.klima_eg", "name": "Klima EG",
                                                                 "rooms": [area.id], "heat_mode": "cheaper"}]),
                                   "oil_price": 1.10, "power_price": 0.25})
    room_temp(21.5)
    await tick(30)
    assert mgr.ac.costs()["cheaper"] and ac["state"] == "off"
    room_temp(20.5)                                                               # needs heat -> cheaper
    await tick(2)
    assert ac["state"] == "heat" and room.decision.reason == "ac"
    # the Midea device reports its real power and an energy counter: SmartHeat finds and uses them
    reg.async_get_or_create("sensor", "midea", "ac1_power", suggested_object_id="klima_eg_echtzeit_leistung",
                            device_id=dev.id, original_name="Echtzeit-Leistung")
    reg.async_get_or_create("sensor", "midea", "ac1_now", suggested_object_id="klima_eg_aktueller_energieverbrauch",
                            device_id=dev.id, original_name="Aktueller Energieverbrauch")
    reg.async_get_or_create("sensor", "midea", "ac1_total", suggested_object_id="klima_eg_gesamtenergieverbrauch",
                            device_id=dev.id, original_name="Gesamtenergieverbrauch")
    hass.states.async_set("sensor.klima_eg_aktueller_energieverbrauch", "0.4",
                          {"unit_of_measurement": "kWh", "device_class": "energy"})
    energy = [6004.51]

    def meters(w):
        hass.states.async_set("sensor.klima_eg_echtzeit_leistung", str(w), {"unit_of_measurement": "W", "device_class": "power"})
        hass.states.async_set("sensor.klima_eg_gesamtenergieverbrauch", f"{energy[0]:.2f}",
                              {"unit_of_measurement": "kWh", "device_class": "energy", "state_class": "total_increasing"})
    for _ in range(25):
        meters(720)
        energy[0] += 0.012
        await tick()
    u = next(x for x in mgr.ac.status()["units"] if x["id"] == "u1")
    assert u["power_entity_used"] == "sensor.klima_eg_echtzeit_leistung"
    assert u["energy_entity_used"] == "sensor.klima_eg_gesamtenergieverbrauch"   # total, not "current"
    assert u["power_now"] == 720 and u["power_learned"] == 720 and u["power_used"] == 720
    tm = u["today_measured"]
    assert tm["source"] == "counter" and 0.25 <= tm["heat"] <= 0.31 and tm["cost"] is not None
    # solar surplus now reckons with the measured 720 W instead of the 900 W set
    assert next(c for c in mgr.house_status()["pv"]["consumers"] if c["id"] == "acu:u1")["power"] == 720
    # a counter in the wrong scale (×100) is not believed – the power readings win
    for _ in range(35):
        meters(720)
        energy[0] += 1.2
        await tick()
    tm = mgr.ac.status()["today_measured"]
    assert tm["source"] == "power" and 0.6 <= tm["heat"] <= 0.8
    meters(0)

    # warm enough: the AC pauses – the radiators stay low meanwhile (no jump to 21 and back)
    room_temp(21.4)
    await tick(2)                                     # minimum run time long reached (metering above)
    assert ac["state"] == "off" and room.decision.reason == "ac", room.decision
    # but nobody may claim the switched-off AC heats
    u = room.status()["ac_unit"]
    assert u["running"] is False and u["pause"] is True
    assert room.manager.store.runtime["room_log"][area.id][-1].get("ac_pause") is True
    room_temp(20.6)                                   # cooling down a bit, AC still in its pause
    await tick(3)
    assert ac["state"] == "off" and room.decision.reason == "ac"
    room_temp(20.3)                                   # clearly too cold: radiators take over
    await tick()
    assert room.decision.reason != "ac" and room.decision.temp == 21
    await tick(20)                                    # pause over: the AC heats again
    assert ac["state"] == "heat" and room.decision.reason == "ac"
    assert room.status()["ac_unit"]["running"] is True and room.status()["ac_unit"]["pause"] is False
    # heating window of the weekday ends (asleep): off at once, even inside the minimum run time
    w = mgr.ac.heat_window(dt_util.now().date())
    day_key = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"][dt_util.now().weekday()]
    until = (dt_util.now() + timedelta(minutes=2)).strftime("%H:%M")
    await mgr.async_save_settings({"ac_heat_times": {**mgr.store.settings["ac_heat_times"], day_key: {"from": "07:30", "until": until}}})
    await tick(3)
    assert ac["state"] == "off" and room.decision.reason != "ac" and room.decision.temp == 21   # radiators take over
    u = next(x for x in mgr.ac.status()["units"] if x["id"] == "u1")
    assert u["quiet"] is True and u["heat_from"] == "07:30"
    await tick(25)
    assert ac["state"] == "off"                                                  # stays off at night
    await mgr.async_save_settings({"ac_heat_times": {**mgr.store.settings["ac_heat_times"], day_key: {"from": "07:30", "until": "23:59"}}})
    await tick(2)
    assert ac["state"] == "heat" and room.decision.reason == "ac"                # window open again
    # wood stove heats: its heat costs nothing -> AC off at once (even inside the minimum run time)
    hass.states.async_set("sensor.holzofen_vl", "62", {"device_class": "temperature", "unit_of_measurement": "°C"})
    await mgr.async_save_settings({"wood_entity": "sensor.holzofen_vl"})
    await tick(2)
    assert ac["state"] == "off" and room.decision.reason != "ac" and room.decision.temp == 21
    u = next(x for x in mgr.ac.status()["units"] if x["id"] == "u1")
    assert u["wood"] is True and u["reason"] is None
    await tick(25)
    assert ac["state"] == "off"                                                  # stays off while the stove runs
    hass.states.async_set("sensor.holzofen_vl", "30", {"device_class": "temperature", "unit_of_measurement": "°C"})
    await tick(2)
    assert ac["state"] == "heat" and room.decision.reason == "ac"                # stove out: cheaper heat again
    # somebody changes the AC by hand -> SmartHeat keeps out for 3 h
    ac["temperature"] = 18
    ac_state()
    await tick(3)
    assert mgr.house_status()["ac"]["units"][0]["reason"] == "manual"
    assert ac["temperature"] == 18 and room.decision.reason != "ac"
    mgr.store.runtime["ac"].clear()
    ac["state"] = "off"
    ac_state()

    # summer: heating season off -> cool above 25.5, stop when a window opens
    hass.states.async_set("input_boolean.heizsaison", "off")
    await mgr.async_save_settings({"season_entity": "input_boolean.heizsaison"})
    room_temp(26.2)
    await tick(2)
    assert ac["state"] == "cool" and ac["temperature"] == 24
    hass.states.async_set("binary_sensor.bad_fenster", "on", {"device_class": "window"})
    await hass.async_block_till_done()
    await tick(2)
    assert ac["state"] == "off"                                                  # window: off at once
    days = mgr.house_status()["ac"]["today"]
    assert days.get("heat", 0) > 0 and days.get("cool", 0) > 0 and days["commands"] <= 18   # +3: night stop and restart, +3: wood stove stop and restart
    # switched on with the remote: the beep is switched off as well
    hass.states.async_set("switch.klima_eg_signalton", "on")
    ac["state"] = "cool"
    ac_state()
    await hass.async_block_till_done()
    assert hass.states.get("switch.klima_eg_signalton").state == "off"


async def test_ventilation_not_annoying(hass, setup, freezer):
    """'Lüften' – 'genug gelüftet' – and right away 'Lüften' again: no more."""
    area, calls, client, set_state, ws_factory = setup
    # fixed time of day (10:00 local, next day): daily counters must not roll over mid-test
    _t = dt_util.now() + timedelta(days=1)
    freezer.move_to(dt_util.as_utc(_t.replace(hour=10, minute=0, second=0, microsecond=0)))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    mgr = hass.data[DOMAIN]["manager"]
    from custom_components.smartheat.websocket import _clean_room
    reg = er.async_get(hass)
    for oid, dc in (("bad_t", "temperature"), ("bad_h", "humidity")):
        e = reg.async_get_or_create("sensor", "test", oid, suggested_object_id=oid)
        reg.async_update_entity(e.entity_id, area_id=area.id)

    def air(t, rh):
        hass.states.async_set("sensor.bad_t", str(t), {"device_class": "temperature", "unit_of_measurement": "°C"})
        hass.states.async_set("sensor.bad_h", str(rh), {"device_class": "humidity", "unit_of_measurement": "%"})

    fired = []
    orig = mgr.async_fire_event
    mgr.async_fire_event = lambda kind, area_id, **kw: (fired.append((kind, kw)), orig(kind, area_id, **kw))[1]
    air(21.0, 72)
    hass.states.async_set("sensor.out_t", "2", {"device_class": "temperature", "unit_of_measurement": "°C"})
    room = await mgr.async_save_room(area.id, _clean_room(hass, area.id, {"thermostats": [{"entity_id": "climate.bad_trv"}],
                                                                          "humidity_max": 60}), push_schedule=False)

    async def tick(minutes=1):
        for _ in range(minutes):
            freezer.tick(timedelta(minutes=1))
            async_fire_time_changed(hass)
            await hass.async_block_till_done()

    kinds = lambda k: [f for f in fired if f[0] == k]  # noqa: E731
    await tick(10)
    assert not kinds("ventilation_recommended")          # has to hold 15 minutes first
    await tick(6)
    assert len(kinds("ventilation_recommended")) == 1
    # window open: values checked, not just the clock
    hass.states.async_set("binary_sensor.bad_fenster", "on", {"device_class": "window"})
    await hass.async_block_till_done()
    await tick(4)
    assert not kinds("ventilation_done")                  # still 72 %
    air(19.5, 52)                                         # air exchanged
    await tick()
    done = kinds("ventilation_done")
    assert done and done[0][1]["result"] == "done" and done[0][1]["rh_after"] < 55
    assert room.status()["ventilation"]["airing"]["done"]
    hass.states.async_set("binary_sensor.bad_fenster", "off", {"device_class": "window"})
    await hass.async_block_till_done()
    # walls give moisture back: humid again after closing -> rest, no new message
    air(20.5, 68)
    await tick(60)
    assert len(kinds("ventilation_recommended")) == 1
    assert room.status()["ventilation"]["rest_until"]
    await tick(70)                                        # rest (2 h) over -> one more, marked as "again"
    recs = kinds("ventilation_recommended")
    assert len(recs) == 2 and recs[1][1]["again"]

    # airing too long in the cold: "bitte schließen", not endless airing
    hass.states.async_set("binary_sensor.bad_fenster", "on", {"device_class": "window"})
    await hass.async_block_till_done()
    await tick(4)
    air(17.0, 80)                                         # cooled down 3.5 K, still humid
    await tick()
    last = kinds("ventilation_done")[-1][1]
    assert last["result"] == "cold"


async def test_aqara_internal_sensor_gap_and_external_feed(hass, setup, freezer, monkeypatch):
    """WC: Aqara E1 measures 22.4 °C at the radiator, the room has 16.9 °C – it never heats."""
    area, calls, client, set_state, ws_factory = setup
    mgr = hass.data[DOMAIN]["manager"]
    from homeassistant.helpers import device_registry as dr
    from custom_components.smartheat.websocket import _clean_room
    published = []

    async def _pub(call):
        published.append(json.loads(call.data["payload"]) if isinstance(call.data.get("payload"), str) else call.data)

    async def _sub(self, topic, cb):
        return lambda: None

    monkeypatch.setattr(RoomController, "_mqtt_subscribe", _sub)
    hass.services.async_register("mqtt", "publish", _pub)
    reg = er.async_get(hass)
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    dev = dr.async_get(hass).async_get_or_create(config_entry_id=entry.entry_id, identifiers={("mqtt", "wc_e1")})
    reg.async_update_entity("climate.bad_trv", device_id=dev.id)
    reg.async_get_or_create("select", "mqtt", "0xwc_sensor_zigbee2mqtt", suggested_object_id="wc_sensor", device_id=dev.id)
    hass.states.async_set("select.wc_sensor", "internal", {"options": ["internal", "external"]})
    t = reg.async_get_or_create("sensor", "test", "wc_t", suggested_object_id="wc_raum")
    reg.async_update_entity(t.entity_id, area_id=area.id)
    hass.states.async_set("sensor.wc_raum", "16.9", {"device_class": "temperature", "unit_of_measurement": "°C"})
    flat = {d: [{"start": "00:00", "temp": 21.0}] for d in ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]}
    room = await mgr.async_save_room(area.id, _clean_room(hass, area.id, {
        "thermostats": [{"entity_id": "climate.bad_trv", "kind": "aqara_e1", "z2m_name": "WC E1"}],
        "schedule": flat, "night_setback": {"enabled": False}}), push_schedule=False)
    # the thermostat reports 22.4 °C next to the radiator and does not heat
    hass.states.async_set("climate.bad_trv", "heat", {"temperature": 21.0, "current_temperature": 22.4,
                                                      "min_temp": 5, "max_temp": 30, "hvac_action": "idle"})

    async def tick(minutes=1):
        for _ in range(minutes):
            freezer.tick(timedelta(minutes=1))
            async_fire_time_changed(hass)
            await hass.async_block_till_done()

    await tick()
    gap = room.status()["sensor_gap"]
    assert gap and gap["trv"] == 22.4 and gap["room"] == 16.9 and gap["can_external"] and not gap["external"]
    # switch on "Raumtemperatur an das Thermostat senden"
    cfg = dict(room.cfg)
    cfg["thermostats"] = [{**cfg["thermostats"][0], "external_sensor": True}]
    room = await mgr.async_save_room(area.id, _clean_room(hass, area.id, cfg), push_schedule=False)
    await tick()
    assert {"sensor": "external"} in published
    await tick()
    sent = [p for p in published if "external_temperature_input" in p]
    assert sent and sent[-1] == {"external_temperature_input": 16.9}
    # the device stays on its own sensor (battery change): SmartHeat switches it again (not every minute)
    n = len(published)
    await tick(5)
    assert any(p.get("sensor") == "external" for p in published[n:])
    assert not any("sensor" in p and "external_temperature_input" in p for p in published)
    hass.states.async_set("select.wc_sensor", "external")
    # in external mode the thermostat shows the room value
    hass.states.async_set("climate.bad_trv", "heat", {"temperature": 21.0, "current_temperature": 16.9,
                                                      "min_temp": 5, "max_temp": 30, "hvac_action": "heating"})
    n = len(published)
    await tick(3)
    assert not [p for p in published[n:] if "sensor" in p]       # no spam once it is right

    # the thermostat says "external" but keeps showing its radiator value: the value got lost
    hass.states.async_set("climate.bad_trv", "heat", {"temperature": 21.0, "current_temperature": 23.4,
                                                      "min_temp": 5, "max_temp": 30, "hvac_action": "idle"})
    n = len(published)
    await tick(4)
    assert {"external_temperature_input": 16.9} in published[n:]   # value sent again first
    await tick(20)
    assert {"sensor": "external"} in published[n:]                 # then switched over again
    hass.states.async_set("climate.bad_trv", "heat", {"temperature": 21.0, "current_temperature": 16.9,
                                                      "min_temp": 5, "max_temp": 30, "hvac_action": "heating"})
    await tick(2)

    # the room sensor is briefly gone (restart, cloud): last value kept, the Aqara stays on external
    hass.states.async_set("sensor.wc_raum", "unavailable")
    n = len(published)
    await tick(30)
    assert room.room_temperature_source() == (16.9, "held")
    assert room.current_temperature == 16.9                        # not the 23.4 at the radiator
    assert not any(p.get("sensor") == "internal" for p in published[n:])
    # gone for longer: back to the device's own sensor (no regulating on a stale value)
    await tick(65)
    assert room.room_temperature_source() == (None, None)
    assert {"sensor": "internal"} in published[n:]


async def test_room_sensor_outage_uses_open_neighbour(hass, setup, freezer):
    """Kitchen: its sensor is gone for good -> the openly connected hall, not the radiator value."""
    area, calls, client, set_state, ws_factory = setup
    mgr = hass.data[DOMAIN]["manager"]
    from custom_components.smartheat.websocket import _clean_room
    hall = ar.async_get(hass).async_create("Vorraum")
    reg = er.async_get(hass)
    for room_id, oid in ((area.id, "kueche_raum"), (hall.id, "vorraum_raum")):
        t = reg.async_get_or_create("sensor", "test", oid, suggested_object_id=oid)
        reg.async_update_entity(t.entity_id, area_id=room_id)
    hass.states.async_set("sensor.kueche_raum", "18.6", {"device_class": "temperature", "unit_of_measurement": "°C"})
    hass.states.async_set("sensor.vorraum_raum", "19.4", {"device_class": "temperature", "unit_of_measurement": "°C"})
    flat = {d: [{"start": "00:00", "temp": 21.0}] for d in ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]}
    room = await mgr.async_save_room(area.id, _clean_room(hass, area.id, {
        "thermostats": [{"entity_id": "climate.bad_trv"}], "schedule": flat,
        "night_setback": {"enabled": False}}), push_schedule=False)
    await mgr.async_save_room(hall.id, _clean_room(hass, hall.id, {"thermostats": [], "schedule": flat}), push_schedule=False)
    await mgr.async_save_settings({"room_links": [{"a": hall.id, "b": area.id, "kind": "open"}]})
    # thermostat at the radiator: warm
    hass.states.async_set("climate.bad_trv", "heat", {"temperature": 21.0, "current_temperature": 23.0,
                                                      "min_temp": 5, "max_temp": 30})

    async def tick(minutes=1):
        for _ in range(minutes):
            freezer.tick(timedelta(minutes=1))
            async_fire_time_changed(hass)
            await hass.async_block_till_done()

    await tick()
    assert room.room_temperature_source() == (18.6, "sensor")
    hass.states.async_set("sensor.kueche_raum", "unavailable")
    await tick(10)
    assert room.room_temperature_source() == (18.6, "held") and room.status()["temperature_source"] == "held"
    await tick(90)
    assert room.room_temperature_source() == (19.4, "linked")
    assert room.current_temperature == 19.4 and room.decision.temp == 21     # still heats
    # diagnostics show what SmartHeat sees per sensor
    from custom_components.smartheat.diagnostics import async_get_config_entry_diagnostics
    diag = await async_get_config_entry_diagnostics(hass, hass.config_entries.async_entries(DOMAIN)[0])
    kd = diag["rooms"][area.id]
    assert kd["temperature_source"] == "linked"
    assert any(s["entity_id"] == "sensor.kueche_raum" and s["state"] == "unavailable" for s in kd["sensors"])


async def test_thermostat_coming_online_is_no_manual_change(hass, setup, freezer):
    """Werkstatt after a restart: the Sonoff reappears with SmartHeat's own lower set point."""
    area, calls, client, set_state, ws_factory = setup
    mgr = hass.data[DOMAIN]["manager"]
    from custom_components.smartheat.websocket import _clean_room
    flat = {d: [{"start": "00:00", "temp": 10.0}] for d in ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]}
    room = await mgr.async_save_room(area.id, _clean_room(hass, area.id, {
        "thermostats": [{"entity_id": "climate.bad_trv"}], "schedule": flat,
        "night_setback": {"enabled": False}}), push_schedule=False)

    async def tick(minutes=1):
        for _ in range(minutes):
            freezer.tick(timedelta(minutes=1))
            async_fire_time_changed(hass)
            await hass.async_block_till_done()

    await tick()
    hass.states.async_set("climate.bad_trv", "unavailable", {})
    await tick()
    hass.states.async_set("climate.bad_trv", "heat", {"temperature": 9.0, "current_temperature": 10.2,
                                                      "min_temp": 5, "max_temp": 30})
    await tick()
    assert room.override is None and room.decision.reason == "schedule"
    # a real change afterwards is still recognised
    hass.states.async_set("climate.bad_trv", "heat", {"temperature": 14.0, "current_temperature": 10.2,
                                                      "min_temp": 5, "max_temp": 30})
    await tick()
    assert room.override and room.override["temp"] == 14.0


async def test_olymp_boiler_via_can_bus(hass, setup, freezer):
    """Olymp H220 on the CAN bus (olymp-can-mqtt): found by unique id, only read."""
    area, calls, client, set_state, ws_factory = setup
    _t = dt_util.now() + timedelta(days=1)
    freezer.move_to(dt_util.as_utc(_t.replace(hour=10, minute=0, second=0, microsecond=0)))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    mgr = hass.data[DOMAIN]["manager"]
    from custom_components.smartheat.websocket import _clean_room
    reg = er.async_get(hass)
    ents = {}
    for dom, key in [("sensor", "aussen"), ("sensor", "kessel_ist"), ("sensor", "vorlauf_ist"), ("sensor", "vorlauf_soll"),
                     ("sensor", "feststoffkessel"), ("sensor", "fehler"), ("sensor", "oel_heute"),
                     ("sensor", "programm"), ("sensor", "heizbetrieb"), ("sensor", "ww_soll"),
                     ("binary_sensor", "brenner"), ("binary_sensor", "pumpe"), ("binary_sensor", "mischer_alarm")]:
        ents[key] = reg.async_get_or_create(dom, "mqtt", f"olymp_h220_{key}", suggested_object_id=f"olymp_heizung_{key}").entity_id

    def boiler(**kw):
        for k, v in kw.items():
            hass.states.async_set(ents[k], str(v), {"unit_of_measurement": "°C"} if isinstance(v, float) else {})
    events = []
    hass.bus.async_listen(f"{DOMAIN}_event", lambda e: events.append(e.data))
    await mgr.async_save_settings({"outdoor_temp_entity": "", "weather_entity": "", "no_heat_minutes": 30})
    boiler(aussen=-3.5, kessel_ist=62.0, vorlauf_ist=48.0, vorlauf_soll=50.0, feststoffkessel=7.7, fehler="OK",
           oel_heute=1.2, brenner="on", pumpe="off", mischer_alarm="off")
    flat = {d: [{"start": "00:00", "temp": 22.0}] for d in ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]}
    room = await mgr.async_save_room(area.id, _clean_room(hass, area.id, {
        "thermostats": [{"entity_id": "climate.bad_trv"}], "schedule": flat, "night_setback": {"enabled": False}}),
        push_schedule=False)
    hass.states.async_set("climate.bad_trv", "heat", {"temperature": 22.0, "current_temperature": 18.0, "hvac_action": "heating",
                                                      "min_temp": 5, "max_temp": 30})

    async def tick(minutes=1):
        for _ in range(minutes):
            freezer.tick(timedelta(minutes=1))
            th = hass.states.get("climate.bad_trv")          # the thermostat keeps reporting
            if th is not None:
                hass.states.async_set("climate.bad_trv", th.state, th.attributes)
            async_fire_time_changed(hass)
            await hass.async_block_till_done()

    await tick(5)
    assert mgr.boiler.found and mgr.boiler.online()
    assert mgr.outdoor_temp == -3.5 and mgr.outdoor_source == ents["aussen"]    # outdoor from the boiler
    st = mgr.house_status()["boiler"]
    assert st["kessel_ist"] == 62.0 and st["burner"] is True and st["pump"] is False
    assert st["today"]["ww_min"] >= 4 and st["today"]["heat_min"] == 0          # burner only for the storage
    # heating circuit off (BM8 time program): the radiator cannot get warm – no false alarm
    await tick(40)
    assert room.no_heat is None and not any(e["type"] == "no_heat" for e in events)
    day = mgr.energy.data["days"][dt_util.now().date().isoformat()]
    assert day["wait_min"] >= 30                                                 # rooms waited for heat
    # circuit on, burner on: heating minutes; the radiator stays cold for 30 min -> real alarm
    boiler(pumpe="on")
    await tick(35)
    assert mgr.house_status()["boiler"]["today"]["heat_min"] >= 30
    assert any(e["type"] == "no_heat" for e in events)
    # wood stove from the solid fuel sensor (no own entity set)
    boiler(feststoffkessel=68.0)
    assert mgr.storage.wood_active()
    # the bus service knows it exactly ("Holzofen heizt" = oil boiler locked): that wins over the temperature
    ents["holzbetrieb"] = reg.async_get_or_create("binary_sensor", "mqtt", "olymp_h220_holzbetrieb",
                                                  suggested_object_id="olymp_heizung_holzbetrieb").entity_id
    mgr.boiler._found_at = None
    boiler(holzbetrieb="off")
    await tick()
    assert "holzbetrieb" in mgr.boiler.ents and mgr.boiler.wood_on() is False
    assert not mgr.storage.wood_active()                         # stove still warm, but its pump is off
    boiler(holzbetrieb="on", feststoffkessel=40.0)
    assert mgr.storage.wood_active() and mgr.house_status()["boiler"]["wood_on"] is True
    # "Holz nachlegen" from the bus service -> one reminder (not repeated while it stays on)
    ents["holz_nachlegen"] = reg.async_get_or_create("binary_sensor", "mqtt", "olymp_h220_holz_nachlegen",
                                                     suggested_object_id="olymp_heizung_holz_nachlegen").entity_id
    mgr.boiler._found_at = None
    boiler(holz_nachlegen="off")
    await tick()
    boiler(holz_nachlegen="on", feststoffkessel=63.0)
    await tick(3)
    assert [e["type"] for e in events].count("wood_refill") == 1 and mgr.house_status()["boiler"]["wood_refill"]
    n = mgr.notifier
    title, body = n.message("wood_refill", None, {})
    assert title == "Holz nachlegen" and "63" in body
    # oil burner took over meanwhile: still delivered (later, on arrival), only the text changes
    boiler(holzbetrieb="off", holz_nachlegen="off")
    assert not mgr.notification_resolved("wood_refill", None, {})
    assert n.message("wood_refill", None, {})[0] == "Holzofen ist ausgegangen"
    boiler(holzbetrieb="on")                          # wood added again -> reminder obsolete
    assert mgr.notification_resolved("wood_refill", None, {})
    boiler(holzbetrieb="off")
    # mixer alarm and error code of the bus service -> notifications (once), with what to do
    boiler(mischer_alarm="on")
    hass.states.async_set(ents["fehler"], "BM8: 0x5945", {"hinweis": "Kesselregler kurz stromlos machen."})
    await tick(3)
    assert [e["type"] for e in events].count("boiler_mixer") == 1
    err = [e for e in events if e["type"] == "boiler_error"][0]
    assert err["text"] == "BM8: 0x5945" and err["hint"] == "Kesselregler kurz stromlos machen."
    assert mgr.house_status()["boiler"]["error_hint"] == "Kesselregler kurz stromlos machen."
    title, body = mgr.notifier.message("boiler_error", None, err)
    assert body.endswith("Kesselregler kurz stromlos machen.") and "Bedienmodul" not in body
    # oil: from burner minutes (2.26 l/h); the Oilfox reading only checks it
    hass.states.async_set("sensor.oilfox", "2000", {"unit_of_measurement": "L"})
    await mgr.async_save_settings({"oil_entities": ["sensor.oilfox"]})
    day = mgr.energy.data["days"][dt_util.now().date().isoformat()]
    oil0 = day["oil"]
    await tick(60)
    assert abs(day["oil"] - oil0 - 2.26) < 0.05
    hass.states.async_set("sensor.oilfox", "1991", {"unit_of_measurement": "L"})     # next morning's reading
    await tick()
    assert day.get("oil_fox") == 9 and abs(day["oil"] - oil0 - 2.26) < 0.1        # gauge does not count twice
    e = mgr.energy.status()
    assert e["source"] == "burner" and e["check"]["state"] == "learning" and e["burner_lph"] == 2.26
    assert e["level"] is not None and e["level"] <= 1991
    # Oilfox measures at a fixed time of day, the value arrives later: the burner side is
    # counted up to the measurement time (lastMeasurement), not up to the arrival
    measured = dt_util.utcnow().replace(second=0, microsecond=0) - timedelta(minutes=30)
    hass.states.async_set("sensor.oilfox_last", measured.isoformat(), {"device_class": "timestamp"})
    await mgr.async_save_settings({"oil_time_entity": "sensor.oilfox_last"})
    hass.states.async_set("sensor.oilfox", "1980", {"unit_of_measurement": "L"})
    await tick(2)
    snap = mgr.energy.data["oil_snaps"][-1]
    assert dt_util.parse_datetime(snap["at"]) == measured and snap["level"] == 1980
    assert 30 <= mgr.boiler.data["burner_total"] - snap["bmin"] <= 34        # burner ran since the measurement
    e = mgr.energy.status()
    assert e["readings"][-1]["fox"] == 11 and e["measured_entity"] == "sensor.oilfox_last"
    assert e["level"] < 1980                                                 # minus burner oil since the measurement
    # bus service silent for 30 min
    hass.states.async_set(ents["brenner"], "unavailable")
    await tick(31)
    assert any(e["type"] == "boiler_offline" for e in events)
    assert mgr.house_status()["boiler"]["online"] is False

    # learned: rooms want heat from 05:00, the circuit only starts at 06:00 -> hint
    days = mgr.energy.data["days"]
    base = dt_util.now().date()
    for i in range(1, 4):
        days[(base - timedelta(days=i)).isoformat()] = {"oil": 0.0, "hdd": 0.0, "rod_wh": 0.0, "pv_wh": 0.0, "ac_pv_min": 0,
                                                        "pump_first": 360, "pump_last": 1319, "wait_first": 300, "wait_min": 60}
    st = mgr.house_status()["boiler"]
    assert st["plan"]["groups"] == [{"days": "Mo–So", "periods": [{"start": "00:00", "end": "24:00", "first": area.name, "last": area.name}]}]
    assert st["circuit"] == {"start": "06:00", "end": "22:00"}
    assert st["advice"] == {"want": "05:00", "start": "06:00", "suggest": "04:30", "minutes": 60}
    # day mode of the control unit known (heizbetrieb): learned from it instead of the pump
    for i in range(1, 4):
        days[(base - timedelta(days=i)).isoformat()].update({"comfort_first": 300, "comfort_last": 1259})
    mgr.boiler._plan = None
    assert mgr.house_status()["boiler"]["circuit"] == {"start": "05:00", "end": "21:00"}

    # control unit on standby: the circuit does not heat; setback: no "radiator not warm" alarm
    boiler(brenner="on", pumpe="on", programm="Bereitschaft", heizbetrieb="Heizbetrieb", ww_soll=10.0)
    await tick()
    st = mgr.house_status()["boiler"]
    assert mgr.boiler.heat_available() is False and st["program_off"] and st["program"] == "Bereitschaft"
    assert st["dhw_active"] is False                                   # boiler time program: set point 10 °C = off
    boiler(programm="Automatik 1", heizbetrieb="Absenkbetrieb", ww_soll=55.0)
    await tick()
    st = mgr.house_status()["boiler"]
    assert mgr.boiler.setback() and mgr.boiler.comfort_running() is False and st["mode"] == "Absenkbetrieb"
    assert st["program_auto"] and st["dhw_active"] is True
    events.clear()
    room._noheat = None
    await tick(40)
    assert not any(e["type"] == "no_heat" for e in events)              # lower flow on purpose
    # whole house heating time: at most the elapsed time of the day, not the sum of all rooms
    h = mgr.house_status()
    assert h["heating_minutes_today"] <= dt_util.now().hour * 60 + dt_util.now().minute + 1
    assert h["heating_minutes_today"] == round(mgr.energy.data["days"][dt_util.now().date().isoformat()]["house_heat_min"])
    # switched off: SmartHeat ignores the boiler
    await mgr.async_save_settings({"boiler_use": False})
    assert mgr.house_status()["boiler"]["found"] is False


async def test_ac_heat_window_per_weekday(hass, setup):
    """Heating with the AC only while awake: own times per weekday, holidays like their profile day."""
    from datetime import datetime
    area, calls, client, set_state, ws_factory = setup
    mgr = hass.data[DOMAIN]["manager"]
    ws = await ws_factory(hass)
    await ws.send_json({"id": 90, "type": "smartheat/settings/save", "settings": {
        "ac_heat_times": {"mon": {"from": "7:30", "until": "25:00"}, "sat": {"from": "08:30", "until": "00:30"}}}})
    res = await ws.receive_json()
    assert res["success"]
    st = mgr.store.settings["ac_heat_times"]
    assert st["mon"] == {"from": "07:30", "until": "21:00"}      # invalid time -> default
    assert st["sat"] == {"from": "08:30", "until": "00:30"} and st["sun"] == {"from": "07:30", "until": "21:00"}
    tz = dt_util.get_default_time_zone()
    times = {d: {"from": "07:30", "until": "21:00"} for d in ["mon", "tue", "wed", "thu", "fri"]}
    times["sat"] = {"from": "08:30", "until": "00:30"}          # Saturday evening until after midnight
    times["sun"] = {"from": "09:00", "until": "21:00"}
    await mgr.async_save_settings({"ac_heat_times": times})
    at = lambda y, mo, d, h, mi: datetime(y, mo, d, h, mi, tzinfo=tz)   # noqa: E731
    ok = mgr.ac.heat_allowed_now
    assert not ok(at(2026, 12, 7, 7, 0)) and ok(at(2026, 12, 7, 7, 30)) and not ok(at(2026, 12, 7, 21, 0))   # Monday
    assert not ok(at(2026, 12, 5, 8, 0)) and ok(at(2026, 12, 5, 23, 30))                                   # Saturday
    assert ok(at(2026, 12, 6, 0, 15)) and not ok(at(2026, 12, 6, 0, 45)) and not ok(at(2026, 12, 6, 8, 59))  # Sunday
    # holiday on a Tuesday, free days use the Saturday profile
    mgr.day_remap = {at(2026, 12, 8, 0, 0).date(): 5}
    assert not ok(at(2026, 12, 8, 8, 0)) and ok(at(2026, 12, 8, 8, 30))
    assert mgr.ac.heat_from_next(at(2026, 12, 8, 6, 0)) == "08:30"
    assert mgr.ac.heat_from_next(at(2026, 12, 7, 22, 0)) == "08:30"          # tomorrow = holiday




async def test_sonoff_backup_auto_without_setpoint_and_z2m_sign_of_life(hass, setup, freezer):
    """Werkstatt: a Sonoff in 'auto' switched itself to 'heat' after every setpoint write, and
    SmartHeat switched it back every 15 min. A thermostat at a steady temperature looked silent
    because Home Assistant does not record unchanged values – Zigbee2MQTT messages count now."""
    area, calls, client, set_state, ws_factory = setup
    published = []

    async def _pub(call):
        published.append(dict(call.data))

    hass.services.async_register("mqtt", "publish", _pub)
    mgr = hass.data[DOMAIN]["manager"]
    from custom_components.smartheat.websocket import _clean_room
    flat = {d: [{"start": "00:00", "temp": 10.0}] for d in ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]}
    room = await mgr.async_save_room(area.id, _clean_room(hass, area.id, {
        "thermostats": [{"entity_id": "climate.bad_trv", "kind": "sonoff_trvzb", "z2m_name": "Werkstatt TRV",
                         "device_backup": True}], "schedule": flat, "night_setback": {"enabled": False},
        "overshoot_protect": False}), push_schedule=False)
    await hass.async_block_till_done()
    assert hass.states.get("climate.bad_trv").state == "auto"
    assert not [c for c in calls if c[0] == "set_temperature"]       # auto: no setpoint write

    async def tick(n):
        for _ in range(n):
            freezer.tick(timedelta(minutes=1))
            mgr.z2m_message("zigbee2mqtt/Werkstatt TRV")   # it answers, values unchanged
            async_fire_time_changed(hass)
            await hass.async_block_till_done()

    set_state("auto", 10.0)                                 # its own schedule shows 10 °C
    await hass.async_block_till_done()
    n = len(calls)
    await tick(180)
    assert calls[n:] == []                                  # nothing to do for 3 hours
    assert not room.link_problem()
    assert not [p for p in published if p["topic"].endswith("/get")]   # never had to ask
    assert room.status()["silent_thermostats"] == []
    # boost: plain "heat" with a setpoint
    await room.async_boost(24, 30)
    await hass.async_block_till_done()
    st = hass.states.get("climate.bad_trv")
    assert st.state == "heat" and st.attributes["temperature"] > 10
    # bridge and command topics are no sign of life
    mgr.z2m_seen.clear()
    mgr.z2m_message("zigbee2mqtt/bridge/state")
    mgr.z2m_message("zigbee2mqtt/Werkstatt TRV/set")
    assert mgr.z2m_seen == {}
