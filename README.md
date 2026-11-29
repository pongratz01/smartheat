# SmartHeat – raumbasierte Heizungssteuerung für Home Assistant

Custom Integration mit eigenem Panel „Heizung“ in der Seitenleiste und einer Dashboard-Karte.
Unterstützt Sonoff TRVZB und Aqara E1 (über Zigbee2MQTT), Tado (V1, V2, V3, V3+ über die Cloud, V3/V3+ über HomeKit, tado X über Matter) und jedes andere `climate`-Thermostat –
dazu Klimaanlagen als Zusatzheizung mit Sonnenstrom, einen Heizstab und die Auswertung des Heizölverbrauchs.

## Funktionen

**Regelung**
- Räume = Bereiche aus Home Assistant, Thermostate werden automatisch vorgeschlagen
- Grafischer Heizplan je Raum (optional je Thermostat), ziehbare Schaltpunkte, Heizprofile (z. B. Normal / Homeoffice / Gäste)
- Nachtruhe, Boost, Handänderungen am Thermostat werden erkannt
- Fenster/Türen aus dem Raum (oder Erkennung per Temperatursturz), Pause nach X Minuten
- Heizsaison-Schalter, Sommerpause, Kälteausgleich, lernendes Vorheizen, Sonnenseiten mit Wetterprognose
- Anwesenheit mit Heimkehr-Erkennung (GPS/Ankunftszeit), Urlaub (geplant oder über eigenen Helfer)
- Freie Tage (Workday-Sensor oder Kalender) → Heizzeiten eines anderen Wochentags
- Heizzeiten als Backup auf Sonoff/Aqara (mit Bestätigung), Ventilschutz außerhalb der Heizsaison
- Raumsensor-Temperatur ans Thermostat senden oder Thermostat automatisch kalibrieren

**Wetter**
- Warnung „Fenster offen – es regnet/schneit“ (auch außerhalb der Heizsaison)
- Vorschlag, die Heizsaison ein- oder auszuschalten (Vorhersage der nächsten 3 Tage, Frost)
- Ölverbrauch der nächsten Tage laut Wettervorhersage; Reichweite rechnet mit der Vorhersage

**Raumklima & Überwachung**
- Lüftungsempfehlung (Feuchte innen/außen, CO₂), Schimmelrisiko (DIN 4108-2)
- Sensor-Check (erreichbar, Lebenszeichen je Gerät, plausibel, Batterie), Fallback auf Thermostat-Temperatur
- „Heizkörper wird nicht warm“, Hinweis auf langsam aufheizende Räume (hydraulischer Abgleich)

**Energie**
- Heizöl aus Tank-Sensoren (z. B. Oilfox): Verbrauch pro Tag, Nachfüllungen, Kosten, Verbrauch je Heizgradtag, Reichweite, Erinnerung
- PV-Überschuss (z. B. Solax): Heizstab (Shelly) und Klimaanlagen (Wärmepumpe) heizen mit Sonnenstrom, Heizkörper werden dabei abgesenkt
- Speicher im Heizschrank mit zwei Fühlern (oben/unten) – Pufferspeicher mit Warmwasser-Wärmetauscher, reiner Puffer oder Trinkwasserspeicher: gespeicherte Wärme in kWh, Heizstab-Grenzen nach Mittel- und Oben-Temperatur, Erkennung „Heizung lädt“ (geschätzt), optional Holz-/Kohleofen (Holztage zählen nicht in den Ölverbrauch je Gradtag), Warnung bei knappem Warmwasser, Legionellenschutz nur bei Trinkwasserspeicher
- Statistiken je Raum und Haus

**Bedienung**
- Panel komplett auf Deutsch, Einstellungen in Tabs mit Suche, Dashboard-Karte `custom:smartheat-room-card`
- Benachrichtigungen an Gruppen/Handys – nur an Personen zu Hause, Abwesende bekommen sie bei Ankunft, wenn noch aktuell
- Wochenbericht, Sprachsteuerung über Assist (Deutsch), Heizplan-Vorschläge aus euren Heimkehrzeiten
- Sicherung (Export/Import)

## Installation

### Über HACS (empfohlen)
1. HACS → ⋮ → *Benutzerdefinierte Repositories* → `https://github.com/pongratz01/smartheat`, Typ *Integration*.
2. „SmartHeat“ installieren, Home Assistant neu starten.
3. *Einstellungen → Geräte & Dienste → Integration hinzufügen → SmartHeat*.

### Manuell
Ordner `custom_components/smartheat` nach `/config/custom_components/` kopieren, neu starten, Integration hinzufügen.

## Aktionen für Automationen

| Aktion | Zweck |
|---|---|
| `smartheat.boost` | Raum/Etage kurz aufheizen (`area`, `floor`, `temperature`, `minutes`) |
| `smartheat.reset` | zurück zum Heizplan |
| `smartheat.set_profile` | Heizprofil umschalten |
| `smartheat.vacation_start` / `vacation_stop` | Urlaub |
| `smartheat.valve_exercise` | Ventilschutz jetzt ausführen |

Ereignisse auf dem Bus: `smartheat_event` mit `type` (z. B. `window_open`, `mould_risk`, `oil_low`, `pv_switch`).

## Dashboard-Karte

```yaml
type: custom:smartheat-room-card
area: wohnzimmer
name: Wohnzimmer   # optional
compact: false     # optional
```

## Sprachbefehle (Assist)

SmartHeat legt `custom_sentences/de/smartheat.yaml` an, z. B. „Mach das Bad warm“, „Wie warm ist es in der Werkstatt?“,
„Wie läuft die Heizung?“, „Wir fahren in den Urlaub“.

## Hinweise

- **Tado V1/V2/V3/V3+ über die Cloud**: Seit 2026 Tageslimit (ohne Auto-Assist ca. 100 Anfragen). SmartHeat zählt seine Befehle, spart kleine Korrekturen ein und kann Tado in ruhigem Takt selbst abfragen. V3/V3+ lassen sich zusätzlich lokal über HomeKit einbinden, tado X über Matter – dann ohne Limit.
- **Versionen**: Jede Version wird automatisch als GitHub-Release veröffentlicht (Änderungen in `custom_components/smartheat/CHANGELOG.md`).
- **Aqara E1** meldet nicht, ob es heizt – SmartHeat schätzt es aus Soll/Ist.
- **Sonoff TRVZB** mit Backup läuft im Modus `auto`.
- **Benachrichtigungsgruppen**: unterstützt werden Gruppen aus der `configuration.yaml` (`notify: - platform: group`).

## Entwicklung

```bash
pip install pytest-homeassistant-custom-component
pytest
```

## Lizenz

Copyright (c) 2026 pongratz01. Alle Rechte vorbehalten – siehe [LICENSE](LICENSE).
