"""Constants for SmartHeat."""
DOMAIN = "smartheat"
NAME = "SmartHeat"

STORAGE_KEY = f"{DOMAIN}.config"
RUNTIME_KEY = f"{DOMAIN}.runtime"
STORAGE_VERSION = 1

SIGNAL_UPDATE = f"{DOMAIN}_update"          # payload: area_id
SIGNAL_ROOMS_CHANGED = f"{DOMAIN}_rooms"    # rooms added / removed
SIGNAL_HOUSE = f"{DOMAIN}_house"            # house level values changed

PANEL_URL = "smartheat"
STATIC_URL = "/smartheat_static"
PANEL_JS = "smartheat-panel.js"

KIND_SONOFF = "sonoff_trvzb"
KIND_AQARA = "aqara_e1"
KIND_TADO = "tado"              # cloud: official integration (V1, V2, V3, V3+) or tado X cloud add-ons
KIND_TADO_LOCAL = "tado_local"  # local: V3/V3+ via HomeKit, tado X via Matter – no daily limit
KIND_GENERIC = "generic"
KINDS = [KIND_SONOFF, KIND_AQARA, KIND_TADO, KIND_TADO_LOCAL, KIND_GENERIC]
# integrations that talk to the tado cloud (daily request limit since 2026)
TADO_CLOUD_PLATFORMS = {"tado", "tado_x", "tado_hijack", "tado_ce"}
BACKUP_KINDS = [KIND_SONOFF, KIND_AQARA]

WINDOW_DEVICE_CLASSES = {"window", "door", "opening", "garage_door"}

DEFAULT_SETTINGS = {
    "z2m_base_topic": "zigbee2mqtt",
    "frost_temp": 7.0,
    "window_open_delay": 2,        # minutes
    "window_close_delay": 1,       # minutes
    "manual_override": "next_switch",  # next_switch | duration | ignore
    "manual_override_minutes": 120,
    "cloud_min_interval": 120,     # seconds between commands to cloud devices (tado)
    "resync_minutes": 15,          # resend if a thermostat drifted from the target
    # tado cloud (V1/V2/V3/V3+ through the official integration): daily request limit
    "tado_auto_assist": False,     # with Auto-Assist tado allows far more requests
    "tado_daily_writes": 40,       # SmartHeat commands per day to all tado cloud thermostats
    "tado_poll_minutes": 0,        # 0 = tado integration polls itself; >0 = SmartHeat refreshes
    # outdoor
    "weather_entity": "",          # "" = first weather.* entity
    "outdoor_temp_entity": "",     # optional sensor, preferred over weather
    "outdoor_humidity_entity": "",
    "summer_enabled": False,
    "summer_temp": 18.0,           # heating off when the smoothed outdoor temp is above
    "cold_boost_enabled": False,
    "cold_boost_below": -5.0,
    "cold_boost_delta": 0.5,
    "preheat_enabled": True,
    "preheat_max_minutes": 120,
    # humidity
    "humidity_max": 60.0,
    "insulation": "standard",      # old | standard | insulated
    "co2_max": 1000,               # ppm: recommend airing above
    # presence
    "presence_enabled": False,
    "presence_persons": [],        # [] = all person.* entities
    "away_delay": 15,              # minutes nobody home before lowering
    "away_temp": 17.0,             # never heat above this while away
    "return_enabled": True,        # detect return via GPS and heat up in time
    "return_near_km": 2.0,
    "return_predict": True,        # also earlier: steady approach at travel speed + arrival time
    "return_distance_only": [],    # persons who drive around nearby (work): only the distance counts
    # vacation
    "vacation_start": "",          # ISO datetime or ""
    "vacation_end": "",
    "vacation_temp": 15.0,
    "vacation_entity": "",         # input_boolean / switch: on = vacation
    # heating season helper (input_boolean / switch): off = no heating season
    "season_entity": "",
    # valve exercise outside the heating season
    "valve_exercise_enabled": True,
    "valve_exercise_day": 1,       # day of month
    "valve_exercise_time": "11:00",
    "valve_exercise_minutes": 5,
    "bleed_minutes": 15,           # "Entlüften": all valves fully open
    # free days (public holidays, home office …)
    "free_day_entity": "",         # binary_sensor (workday: off = free day) or calendar.*
    "free_day_keywords": "",       # calendar: comma separated words, "" = all-day events
    "free_day_profile": "sun",     # weekday whose heating times apply
    # sensor health
    "health_enabled": True,
    "health_stale_hours_sensor": 3,       # temperature / humidity sensors
    "health_stale_hours_window": 26,      # contact sensors report rarely
    "health_stale_hours_thermostat": 6,
    "thermostat_silent_minutes": 120,
    "auto_calibrate": True,               # Aqara valve problem: recalibrate automatically (once a day)
    "sensor_compensation": True,          # thermostat reads warmer than the room sensor: raise its setpoint
    "aqara_valve_detection_off": True,    # keep Aqara "Valve detection" off (false alarms in slow rooms)     # no answer from a thermostat: ask again, then tell
    "wood_refill_night_start": "22:00",   # "Holz nachlegen" not at night
    "wood_refill_night_end": "05:30",     # Mon–Fri
    "wood_refill_night_end_free": "07:30",  # Sat, Sun, public holidays, free days
    "no_heat_minutes": 90,                # radiator does not get warm
    # weekly report
    "weekly_report_day": "sun",
    "weekly_report_time": "18:00",
    # oil (Oilfox etc.)
    "oil_entities": [],            # tank level sensors in litres (summed)
    "oil_time_entity": "",         # timestamp of the gauge's measurement ("" = found on the gauge's device)
    "oil_price": 1.00,             # €/l
    "oil_refill_threshold": 50,    # litres rise = refill
    "oil_tank_litres": 0,          # size of the tank(s) in litres (0 = not set)
    "oil_tank_fill_pct": 95,       # tanks may be filled up to this share
    "oil_warn_litres": 500,
    "oil_warn_days": 21,
    "hdd_base": 15.0,
    # heating rod (e.g. Shelly) and PV surplus
    "rod_entity": "",
    "rod_power": 3000,
    "rod_power_entity": "",
    "rod_temp_entity": "",
    "rod_max_temp": 60,            # heating rod off when the tank (mean) reaches this
    "rod_max_top": 75,             # safety: off when the top sensor reaches this
    # hot water / buffer tank
    "storage_top_entity": "",
    "storage_bottom_entity": "",
    "storage_volume": 220,         # litres (Olymp HS220: 220 l buffer)
    "storage_type": "combi",       # combi (buffer + hot water exchanger) | dhw (drinking water) | buffer
    "wood_entity": "",             # optional: wood/coal stove (pump switch, power or flow temperature)
    "wood_power_min": 10,          # W – pump power above this = stove running
    "wood_temp_min": 50,           # °C – stove flow temperature above this = stove running
    "hot_water_min": 45,           # °C at the top – below: "hot water running low"
    "legionella_enabled": True,
    "legionella_temp": 60,
    "legionella_days": 7,
    "rod_pv": True,
    "pv_enabled": False,
    "pv_grid_entity": "",          # grid power sensor (Solax: feed-in power)
    "pv_grid_sign": "export_positive",
    "pv_battery_entity": "",
    "pv_battery_min_soc": 90,
    "pv_margin": 200,
    "pv_min_on": 10,
    "pv_min_off": 5,
    "pv_priority": "rod_first",    # rod_first | rooms_first
    "pv_trv_reduce": 2.0,          # lower radiator thermostats while the AC heats with PV
    "pv_ac_boost": 1.0,            # AC may heat this much above the schedule with PV
    "ac_power_default": 900,
    # air conditioners per floor / room group (heat pumps): [{id, entity, name, rooms, heat_mode, cool, pv, power}]
    "ac_units": [],
    "ac_support_gap": 1.5,         # rooms this far below target ...
    "ac_support_minutes": 20,      # ... for this long -> the AC helps the radiators
    "ac_min_outdoor": -15.0,       # no AC heating below this outdoor temperature
    "ac_cop7": 3.2,                # efficiency of the AC at +7 °C (gets lower when colder)
    "boiler_efficiency": 0.85,
    "power_price": 0.30,           # €/kWh electricity
    "power_price_entity": "",      # optional sensor with the current price (€/kWh)
    "ac_cool_enabled": True,       # cool outside the heating season
    "ac_cool_start": 25.5,         # start cooling above this average room temperature
    "ac_cool_target": 24.0,
    "ac_cool_pv": True,            # with solar surplus also pre-cool when nobody is home
    "ac_cool_night": True,         # allow cooling 22–6 h
    # heating with the AC only in this window per weekday (nobody wants it running while asleep)
    "ac_wood_block": True,         # wood stove running: ACs do not heat (wood is free)
    "ac_heat_times": {d: {"from": "07:30", "until": "21:00"} for d in ("mon", "tue", "wed", "thu", "fri", "sat", "sun")},
    "ac_min_run": 30,              # minutes an AC started by SmartHeat runs at least
    "ac_min_pause": 20,            # minutes before SmartHeat starts it again
    # heating profiles
    "profiles": ["Normal"],
    "active_profile": "Normal",
    "profile_entity": "",          # input_select whose option names the profile
    # rooms that influence each other: [{"a", "b", "kind": open|stairs, "share_windows"}]
    "room_links": [],
    "guest_entity": "",            # optional helper switch: guests here -> never "nobody home"
    # close valves early so rooms do not overshoot (learned per room)
    "overshoot_protect": True,
    # weather outlook
    "rain_warning": True,
    # airing: rest after airing and max recommendations per room and day
    "ventilation_rest_hours": 2.0,
    "ventilation_max_per_day": 4,          # open window while it rains/snows -> push
    "season_hint": True,           # suggest switching the heating season helper
    "season_start_below": 12,      # °C mean of the next 3 days
    "season_stop_above": 16,
    # sunny rooms
    "sun_enabled": False,
    "sun_reduce": 0.5,
    # boost
    "boost_temp": 24.0,
    "boost_minutes": 30,
    # window detection by temperature drop
    "drop_detect_delta": 1.0,      # °C drop …
    "drop_detect_minutes": 5,      # … within this many minutes
    "drop_pause_minutes": 15,      # heating pause after a detected drop
    # notifications
    "notify_targets": [],          # [{"service": "mobile_app_x", "name": "Max", "events": [...]}]
    "notify_presence": True,       # only people at home, others on arrival
    # sent as critical notification (Companion App: through silent mode / focus), at once, also in quiet hours
    "notify_critical": ["boiler_error", "boiler_mixer", "boiler_offline", "no_heat"],
    "notify_person_map": {},       # service -> person.x ("-" = always deliver)
    "notify_quiet_start": "22:00",
    "notify_quiet_end": "07:00",
    "window_long_minutes": 20,
    "battery_low": 15,
    "floorplan": {},               # drawn floor plan (imported in the panel; stays in this HA, not in the code)
    "boiler_use": True,            # use the Olymp boiler (CAN bus via olymp-can-mqtt) when found
    "burner_lph": 2.26,            # l/h of the burner nozzle (Danfoss 0,50 gph at 10 bar); fine-tuned by the tank gauge
}

DEFAULT_HEAT_RATE = 1.5  # °C per hour until SmartHeat has learned the room

DEFAULT_NIGHT = {"enabled": False, "start": "22:00", "end": "06:00", "temp": 17.0}
