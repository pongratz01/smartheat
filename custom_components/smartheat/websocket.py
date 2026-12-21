"""WebSocket API used by the SmartHeat panel."""
from __future__ import annotations

import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect

from .const import BACKUP_KINDS, DEFAULT_SETTINGS, DOMAIN, KINDS, PANEL_JS, SIGNAL_HOUSE, SIGNAL_UPDATE, STATIC_URL
from .labels import describe_device
from .notify import EVENT_KINDS, EVENT_LABELS
from homeassistant.util import dt as dt_util

VERSION = "0.29.0"
from .helpers import area_candidates, detect_kind
from .room import default_room
from .schedule import validate_schedule


def _mgr(hass: HomeAssistant):
    return hass.data[DOMAIN]["manager"]


def async_register_websocket(hass: HomeAssistant) -> None:
    for cmd in (
        ws_config, ws_candidates, ws_status, ws_subscribe, ws_save_room, ws_delete_room,
        ws_save_settings, ws_override, ws_preview_device, ws_push_device, ws_device_entities,
        ws_notify_test, ws_notify_log, ws_notify_log_clear, ws_exercise, ws_bleed, ws_health, ws_report_preview, ws_notify_info,
        ws_suggestions, ws_suggestion_apply, ws_export, ws_import, ws_dismiss_drop,
        ws_guest, ws_cost_split,
    ):
        websocket_api.async_register_command(hass, cmd)


def _panel_url() -> str:
    from . import _file_version  # noqa: PLC0415
    return f"{STATIC_URL}/{PANEL_JS}?v={_file_version()}"


@websocket_api.websocket_command({vol.Required("type"): "smartheat/config"})
@callback
def ws_config(hass, connection, msg):
    m = _mgr(hass)
    connection.send_result(msg["id"], {
        "settings": m.store.settings, "rooms": m.store.rooms, "kinds": KINDS,
        "weather_entities": sorted(hass.states.async_entity_ids("weather")),
        "notify_services": sorted(hass.services.async_services().get("notify", {}).keys()),
        "notify_events": EVENT_LABELS,
        "notify_info": m.notifier.info(),
        "assist": hass.data[DOMAIN].get("assist"),
        "version": VERSION,
        # same URL as the panel's module: the dashboard card imports it for the system drawing
        "panel_url": _panel_url(),
        "whats_new": getattr(m, "whats_new", None),
        "backup_kinds": BACKUP_KINDS, "default_settings": DEFAULT_SETTINGS,
    })


@websocket_api.websocket_command({vol.Required("type"): "smartheat/candidates"})
@callback
def ws_candidates(hass, connection, msg):
    connection.send_result(msg["id"], area_candidates(hass))


def _status(hass) -> dict:
    m = _mgr(hass)
    return {"rooms": {a: r.status() for a, r in m.rooms.items()}, "house": m.house_status()}


@websocket_api.websocket_command({vol.Required("type"): "smartheat/status"})
@callback
def ws_status(hass, connection, msg):
    connection.send_result(msg["id"], _status(hass))


@websocket_api.websocket_command({vol.Required("type"): "smartheat/subscribe"})
@callback
def ws_subscribe(hass, connection, msg):
    @callback
    def _forward(area_id: str) -> None:
        room = _mgr(hass).rooms.get(area_id)
        if room:
            connection.send_message(websocket_api.event_message(
                msg["id"], {"area_id": area_id, "status": room.status()}
            ))

    @callback
    def _house() -> None:
        connection.send_message(websocket_api.event_message(
            msg["id"], {"house": _mgr(hass).house_status()}
        ))

    unsubs = [
        async_dispatcher_connect(hass, SIGNAL_UPDATE, _forward),
        async_dispatcher_connect(hass, SIGNAL_HOUSE, _house),
    ]

    @callback
    def _unsub() -> None:
        for u in unsubs:
            u()

    connection.subscriptions[msg["id"]] = _unsub
    connection.send_result(msg["id"])


def _clean_room(hass, area_id: str, room: dict) -> dict:
    base = default_room(area_id)
    cfg = {**base, **{k: v for k, v in room.items() if k in base}}
    cfg["area_id"] = area_id
    cfg["schedule"] = validate_schedule(cfg["schedule"])
    therms = []
    seen = set()
    for t in room.get("thermostats", []):
        eid = t["entity_id"]
        if eid in seen or not eid.startswith("climate."):
            continue
        seen.add(eid)
        kind, z2m = detect_kind(hass, eid)
        item = {
            "entity_id": eid,
            "kind": t.get("kind") or kind,
            "z2m_name": t.get("z2m_name") or z2m,
            "device_backup": bool(t.get("device_backup", t.get("kind", kind) in BACKUP_KINDS)),
            "offset": float(t.get("offset", 0) or 0),
            "schedule": validate_schedule(t["schedule"]) if t.get("schedule") else None,
            "external_sensor": bool(t.get("external_sensor", False)),
            "auto_calibrate": bool(t.get("auto_calibrate", False)) and not bool(t.get("external_sensor", False)),
        }
        if item["kind"] not in KINDS:
            raise vol.Invalid(f"Unbekannter Typ {item['kind']}")
        therms.append(item)
    cfg["thermostats"] = therms
    if cfg["window_action"] not in ("off", "frost"):
        cfg["window_action"] = "off"
    cfg["use_presence"] = bool(cfg.get("use_presence", True))
    cfg["ac_pv"] = bool(cfg.get("ac_pv", True))
    cfg["sunny"] = bool(cfg.get("sunny", False))
    cfg["ac_entity"] = cfg.get("ac_entity") if str(cfg.get("ac_entity") or "").startswith("climate.") else None
    cfg["ac_power"] = float(cfg["ac_power"]) if cfg.get("ac_power") not in (None, "") else None
    cfg["profiles"] = {
        str(name): validate_schedule(sched) for name, sched in (cfg.get("profiles") or {}).items()
        if name and name != "Normal" and isinstance(sched, dict)
    }
    cfg["window_drop_detect"] = bool(cfg.get("window_drop_detect", False))
    cfg["overshoot_protect"] = bool(cfg.get("overshoot_protect", True))
    cfg["base_heat"] = bool(cfg.get("base_heat", False))
    cfg["max_temp"] = min(30.0, max(10.0, float(cfg["max_temp"]))) if cfg.get("max_temp") not in (None, "") else None
    if cfg.get("humidity_max") not in (None, ""):
        cfg["humidity_max"] = float(cfg["humidity_max"])
    else:
        cfg["humidity_max"] = None
    if cfg["mode"] not in ("auto", "off"):
        cfg["mode"] = "auto"
    return cfg


@websocket_api.websocket_command({
    vol.Required("type"): "smartheat/room/save",
    vol.Required("area_id"): str,
    vol.Required("room"): dict,
    vol.Optional("push", default=True): bool,
})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_save_room(hass, connection, msg):
    try:
        cfg = _clean_room(hass, msg["area_id"], msg["room"])
    except (ValueError, vol.Invalid) as err:
        connection.send_error(msg["id"], "invalid", str(err))
        return
    room = await _mgr(hass).async_save_room(msg["area_id"], cfg, push_schedule=msg["push"])
    connection.send_result(msg["id"], {"room": cfg, "status": room.status()})


@websocket_api.websocket_command({vol.Required("type"): "smartheat/room/delete", vol.Required("area_id"): str})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_delete_room(hass, connection, msg):
    await _mgr(hass).async_delete_room(msg["area_id"])
    connection.send_result(msg["id"])


@websocket_api.websocket_command({vol.Required("type"): "smartheat/settings/save", vol.Required("settings"): dict})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_save_settings(hass, connection, msg):
    clean = {}
    for key, default in DEFAULT_SETTINGS.items():
        if key in msg["settings"]:
            value = msg["settings"][key]
            if isinstance(default, bool):
                clean[key] = bool(value)
            elif isinstance(default, list):
                clean[key] = list(value or [])
            elif isinstance(default, dict):
                clean[key] = dict(value or {})
            elif isinstance(default, str):
                clean[key] = str(value or "")
            else:
                clean[key] = type(default)(value)
    if "floorplan" in clean:
        fp = clean["floorplan"]
        ok = isinstance(fp, dict) and isinstance(fp.get("floors", []), list) and len(str(fp)) < 200_000
        clean["floorplan"] = fp if ok else {}
    if "notify_critical" in clean:
        clean["notify_critical"] = [k for k in clean["notify_critical"] if k in EVENT_KINDS] \
            if isinstance(clean["notify_critical"], list) else DEFAULT_SETTINGS["notify_critical"]
    if "notify_targets" in clean:
        clean["notify_targets"] = [
            {"service": str(t["service"]).removeprefix("notify."), "name": str(t.get("name") or ""),
             "events": [e for e in t.get("events", []) if e in EVENT_KINDS],
             "events_off": [e for e in t.get("events_off", []) if e in EVENT_KINDS]}
            for t in clean["notify_targets"] if isinstance(t, dict) and t.get("service")
        ]
    if clean.get("free_day_profile", "sun") not in ("mon", "tue", "wed", "thu", "fri", "sat", "sun"):
        clean.pop("free_day_profile")
    if "ac_heat_times" in clean:
        times = {}
        for day, default in DEFAULT_SETTINGS["ac_heat_times"].items():
            w = clean["ac_heat_times"].get(day) if isinstance(clean["ac_heat_times"], dict) else None
            out = {}
            for k in ("from", "until"):
                try:
                    h, m = (int(x) for x in str((w or {}).get(k, default[k])).split(":"))
                    assert 0 <= h < 24 and 0 <= m < 60
                    out[k] = f"{h:02d}:{m:02d}"
                except (ValueError, AssertionError):
                    out[k] = default[k]
            times[day] = out
        clean["ac_heat_times"] = times
    if "valve_exercise_time" in clean:
        try:
            h, m = (int(x) for x in clean["valve_exercise_time"].split(":"))
            assert 0 <= h < 24 and 0 <= m < 60
        except (ValueError, AssertionError):
            clean.pop("valve_exercise_time")
    if clean.get("weekly_report_day", "sun") not in ("mon", "tue", "wed", "thu", "fri", "sat", "sun"):
        clean.pop("weekly_report_day")
    if "profiles" in clean:
        names = [str(n).strip() for n in clean["profiles"] if str(n).strip()]
        clean["profiles"] = ["Normal"] + [n for n in dict.fromkeys(names) if n != "Normal"]
    if clean.get("storage_type", "combi") not in ("combi", "dhw", "buffer"):
        clean.pop("storage_type")
    if clean.get("pv_grid_sign", "export_positive") not in ("export_positive", "import_positive"):
        clean.pop("pv_grid_sign")
    if clean.get("pv_priority", "rod_first") not in ("rod_first", "rooms_first"):
        clean.pop("pv_priority")
    if "notify_person_map" in clean:
        clean["notify_person_map"] = {
            str(k): str(v) for k, v in dict(msg["settings"]["notify_person_map"]).items()
            if v in ("", "-") or str(v).startswith("person.")
        }
    if "ac_units" in clean:
        from .ac_control import normalize_units  # noqa: PLC0415
        clean["ac_units"] = normalize_units(clean["ac_units"])
    if "room_links" in clean:
        from .links import normalize_links  # noqa: PLC0415
        clean["room_links"] = normalize_links(clean["room_links"])
    if "presence_persons" in clean:
        clean["presence_persons"] = [p for p in clean["presence_persons"] if str(p).startswith("person.")]
    for key in ("vacation_start", "vacation_end"):
        if clean.get(key) and dt_util.parse_datetime(clean[key]) is None:
            connection.send_error(msg["id"], "invalid", "Ungültiges Datum")
            return
    if clean.get("insulation", "standard") not in ("old", "standard", "insulated"):
        clean.pop("insulation")
    if clean.get("manual_override", "next_switch") not in ("next_switch", "duration", "ignore"):
        clean.pop("manual_override")
    await _mgr(hass).async_save_settings(clean)
    connection.send_result(msg["id"], _mgr(hass).store.settings)


@websocket_api.websocket_command({
    vol.Required("type"): "smartheat/guest",
    vol.Optional("hours"): vol.Any(None, vol.Coerce(float)),
})
@websocket_api.async_response
async def ws_guest(hass, connection, msg):
    await _mgr(hass).async_set_guest(msg.get("hours"))
    connection.send_result(msg["id"], _mgr(hass).house_status())


@websocket_api.websocket_command({
    vol.Required("type"): "smartheat/cost_split",
    vol.Optional("days", default=30): vol.All(vol.Coerce(int), vol.Range(min=1, max=365)),
})
@callback
def ws_cost_split(hass, connection, msg):
    connection.send_result(msg["id"], _mgr(hass).cost_split(msg["days"]))


@websocket_api.websocket_command({
    vol.Required("type"): "smartheat/dismiss_drop",
    vol.Required("area_id"): str,
})
@websocket_api.async_response
async def ws_dismiss_drop(hass, connection, msg):
    room = _mgr(hass).rooms.get(msg["area_id"])
    if room is None:
        connection.send_error(msg["id"], "not_found", "Raum nicht eingerichtet")
        return
    await room.async_dismiss_drop()
    connection.send_result(msg["id"], room.status())


@websocket_api.websocket_command({
    vol.Required("type"): "smartheat/override",
    vol.Required("area_id"): str,
    vol.Optional("temp"): vol.Coerce(float),
    vol.Optional("minutes"): vol.Any(None, vol.Coerce(int)),
    vol.Optional("clear", default=False): bool,
    vol.Optional("boost", default=False): bool,
})
@websocket_api.async_response
async def ws_override(hass, connection, msg):
    room = _mgr(hass).rooms.get(msg["area_id"])
    if room is None:
        connection.send_error(msg["id"], "not_found", "Raum nicht eingerichtet")
        return
    if msg["boost"]:
        await room.async_boost(msg.get("temp"), msg.get("minutes"))
    elif msg["clear"] or "temp" not in msg:
        await room.async_clear_override()
    else:
        await room.async_set_override(msg["temp"], msg.get("minutes", -1))
    connection.send_result(msg["id"], room.status())


@websocket_api.websocket_command({vol.Required("type"): "smartheat/device_schedule/preview", vol.Required("area_id"): str})
@callback
def ws_preview_device(hass, connection, msg):
    room = _mgr(hass).rooms.get(msg["area_id"])
    connection.send_result(msg["id"], room.device_schedule_payloads() if room else [])


@websocket_api.websocket_command({
    vol.Required("type"): "smartheat/device_schedule/push",
    vol.Required("area_id"): str,
    vol.Optional("entity_id"): str,
})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_push_device(hass, connection, msg):
    room = _mgr(hass).rooms.get(msg["area_id"])
    if room is None:
        connection.send_error(msg["id"], "not_found", "Raum nicht eingerichtet")
        return
    connection.send_result(msg["id"], await room.async_push_device_schedules(msg.get("entity_id")))


@websocket_api.websocket_command({vol.Required("type"): "smartheat/device_entities", vol.Required("area_id"): str})
@callback
def ws_device_entities(hass, connection, msg):
    m = _mgr(hass)
    room = m.store.rooms.get(msg["area_id"]) or {}
    base = m.store.settings["z2m_base_topic"]
    connection.send_result(msg["id"], {
        t["entity_id"]: describe_device(hass, t["entity_id"], base) for t in room.get("thermostats", [])
    })


@websocket_api.websocket_command({vol.Required("type"): "smartheat/notify/log"})
@websocket_api.async_response
async def ws_notify_log(hass, connection, msg):
    """Every message SmartHeat sent (or holds back), newest first – also the ones deleted on the phone."""
    m = _mgr(hass)
    connection.send_result(msg["id"], {"items": m.notifier.log(), "version": VERSION})


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): "smartheat/notify/log_clear"})
@websocket_api.async_response
async def ws_notify_log_clear(hass, connection, msg):
    m = _mgr(hass)
    m.store.runtime["notify_log"] = []
    m.store.async_delay_save_runtime()
    connection.send_result(msg["id"], {"items": []})


@websocket_api.websocket_command({vol.Required("type"): "smartheat/notify/test", vol.Required("service"): str,
                                  vol.Optional("critical", default=False): bool})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_notify_test(hass, connection, msg):
    n = _mgr(hass).notifier
    if not msg["critical"]:
        ok = await n.async_send(msg["service"], "SmartHeat", "Test: So sehen Benachrichtigungen von deiner Heizung aus. 🔥")
    else:
        svc = msg["service"].removeprefix("notify.")
        ok = False
        for dev in n.group_members(svc) or [svc]:      # groups: each phone gets the critical payload
            ok = await n.async_send(dev, "SmartHeat – kritisch", "Test: So kommt eine kritische Meldung "
                                    "(z. B. Kesselfehler) – auch bei Lautlos.", critical=True) or ok
    connection.send_result(msg["id"], {"ok": ok})


@websocket_api.websocket_command({vol.Required("type"): "smartheat/valve_exercise"})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_exercise(hass, connection, msg):
    await _mgr(hass).async_start_exercise("manual")
    connection.send_result(msg["id"], _mgr(hass).house_status())


@websocket_api.websocket_command({vol.Required("type"): "smartheat/bleed", vol.Optional("stop", default=False): bool})
@websocket_api.async_response
async def ws_bleed(hass, connection, msg):
    m = _mgr(hass)
    if msg["stop"]:
        await m.async_stop_exercise()
    else:
        await m.async_start_exercise("bleed")
    connection.send_result(msg["id"], m.house_status())


@websocket_api.websocket_command({vol.Required("type"): "smartheat/health"})
@callback
def ws_health(hass, connection, msg):
    m = _mgr(hass)
    connection.send_result(msg["id"], {a: r.sensor_overview() for a, r in m.rooms.items()})


@websocket_api.websocket_command({vol.Required("type"): "smartheat/report_preview"})
@callback
def ws_report_preview(hass, connection, msg):
    connection.send_result(msg["id"], {"text": _mgr(hass).weekly_report_text()})


@websocket_api.websocket_command({vol.Required("type"): "smartheat/notify/info"})
@callback
def ws_notify_info(hass, connection, msg):
    connection.send_result(msg["id"], _mgr(hass).notifier.info())


@websocket_api.websocket_command({vol.Required("type"): "smartheat/suggestions"})
@websocket_api.async_response
async def ws_suggestions(hass, connection, msg):
    from .suggestions import arrivals_by_weekday, async_presence_transitions, suggest  # noqa: PLC0415
    m = _mgr(hass)
    tr = await async_presence_transitions(hass, m.persons())
    arrivals = arrivals_by_weekday(tr)
    out = []
    for area_id, room in m.rooms.items():
        if not room.cfg.get("use_presence", True) or not room.cfg.get("enabled", True):
            continue
        for sug in suggest(room.schedule, arrivals):
            out.append({"area_id": area_id, **sug})
    dismissed = set(m.store.runtime.get("dismissed_suggestions", []))
    out = [o for o in out if f"{o['area_id']}|{o['day']}|{o['suggested']}" not in dismissed]
    connection.send_result(msg["id"], {"suggestions": out, "days_of_data": len({t.date() for t, _ in tr})})


@websocket_api.websocket_command({
    vol.Required("type"): "smartheat/suggestion/apply",
    vol.Required("area_id"): str, vol.Required("day"): str,
    vol.Required("current"): str, vol.Required("suggested"): str,
    vol.Optional("dismiss", default=False): bool,
})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_suggestion_apply(hass, connection, msg):
    from .suggestions import apply  # noqa: PLC0415
    m = _mgr(hass)
    if msg["dismiss"]:
        lst = m.store.runtime.setdefault("dismissed_suggestions", [])
        lst.append(f"{msg['area_id']}|{msg['day']}|{msg['suggested']}")
        m.store.async_delay_save_runtime()
        connection.send_result(msg["id"])
        return
    room = m.rooms.get(msg["area_id"])
    if room is None:
        connection.send_error(msg["id"], "not_found", "Raum nicht eingerichtet")
        return
    cfg = dict(room.cfg)
    profile = m.active_profile()
    if profile in (cfg.get("profiles") or {}):
        cfg["profiles"] = {**cfg["profiles"], profile: apply(cfg["profiles"][profile], msg["day"], msg["current"], msg["suggested"])}
    else:
        cfg["schedule"] = apply(cfg["schedule"], msg["day"], msg["current"], msg["suggested"])
    await m.async_save_room(msg["area_id"], cfg)
    connection.send_result(msg["id"], {"room": cfg})


@websocket_api.websocket_command({vol.Required("type"): "smartheat/export"})
@websocket_api.require_admin
@callback
def ws_export(hass, connection, msg):
    m = _mgr(hass)
    connection.send_result(msg["id"], {
        "smartheat_export": 1, "version": VERSION, "exported": dt_util.now().isoformat(),
        "settings": m.store.settings, "rooms": m.store.rooms,
    })


@websocket_api.websocket_command({vol.Required("type"): "smartheat/import", vol.Required("data"): dict})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_import(hass, connection, msg):
    data = msg["data"]
    if data.get("smartheat_export") != 1:
        connection.send_error(msg["id"], "invalid", "Das ist keine SmartHeat-Sicherung.")
        return
    try:
        rooms = {a: _clean_room(hass, a, r) for a, r in (data.get("rooms") or {}).items()}
    except (ValueError, vol.Invalid) as err:
        connection.send_error(msg["id"], "invalid", f"Sicherung fehlerhaft: {err}")
        return
    m = _mgr(hass)
    settings = {k: v for k, v in (data.get("settings") or {}).items() if k in DEFAULT_SETTINGS}
    await m.async_save_settings(settings)
    for area_id in list(m.store.rooms):
        if area_id not in rooms:
            await m.async_delete_room(area_id)
    for area_id, cfg in rooms.items():
        await m.async_save_room(area_id, cfg, push_schedule=False)
    connection.send_result(msg["id"], {"rooms": len(rooms)})
