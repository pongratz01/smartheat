# SmartHeat – raumbasierte Heizungssteuerung für Home Assistant

SmartHeat regelt jeden Raum nach eigenem Heizplan. Es zeigt das ganze Haus mit Grundriss, Heizkessel und Ölverbrauch auf einen Blick und meldet sich, wenn etwas nicht stimmt.
Eine eigene Integration mit Panel „Heizung“ in der Seitenleiste und einer Dashboard-Karte, komplett auf Deutsch.

Unterstützt werden:
- **Sonoff TRVZB** und **Aqara E1** über Zigbee2MQTT
- **Tado**: V1, V2, V3 und V3+ über die Cloud, V3/V3+ über HomeKit, tado X über Matter
- jedes andere `climate`-Thermostat
- **Klimaanlagen** als Zusatzheizung
- ein **Heizstab** für Sonnenstrom
- **Heizöl**-Auswertung, z. B. mit Oilfox
- optional ein Öl-Heizkessel über den CAN-Bus, nur lesend

<p align="center">
  <img src="https://raw.githubusercontent.com/pongratz01/smartheat/main/docs/screenshots/uebersicht.png" alt="Übersicht" width="780">
  &nbsp;
  <img src="https://raw.githubusercontent.com/pongratz01/smartheat/main/docs/screenshots/handy.png" alt="Übersicht am Handy" width="200">
</p>

> Alle Screenshots zeigen erfundene Demo-Daten.

## So sieht es aus

| | |
|---|---|
| **Räume** – jeder Raum mit Ist/Soll, Heizplan-Balken, Boost und Hinweisen<br><img src="https://raw.githubusercontent.com/pongratz01/smartheat/main/docs/screenshots/raeume.png" alt="Räume" width="480"> | **Grundriss** – Räume nach Temperatur eingefärbt, Heizkörper und Klimaanlagen mit Live-Werten, per Drag & Drop anpassbar<br><img src="https://raw.githubusercontent.com/pongratz01/smartheat/main/docs/screenshots/grundriss.png" alt="Grundriss" width="480"> |
| **Heizzeiten** – Wochenplan mit ziehbaren Schaltpunkten, Heizprofile, Nachtruhe<br><img src="https://raw.githubusercontent.com/pongratz01/smartheat/main/docs/screenshots/heizzeiten.png" alt="Heizzeiten" width="480"> | **Heizsystem** – gezeichnete Anlage mit Kessel, Pufferspeicher, Holzofen, Mischer und Warmwasser in Echtzeit<br><img src="https://raw.githubusercontent.com/pongratz01/smartheat/main/docs/screenshots/heizsystem.png" alt="Heizsystem" width="480"> |
| **Heizöl** – Tankinhalt, Reichweite, Kosten und der Abgleich „Oilfox gegen Brenner“ je Messung<br><img src="https://raw.githubusercontent.com/pongratz01/smartheat/main/docs/screenshots/oelabgleich.png" alt="Ölabgleich" width="480"> | |

## Funktionen

**Regelung**
- Räume = Bereiche aus Home Assistant; Thermostate, Fenster- und Raumsensoren werden automatisch vorgeschlagen
- Grafischer Heizplan je Raum (optional je Thermostat), ziehbare Schaltpunkte, Heizprofile (z. B. Normal / Homeoffice / Gäste)
- Nachtruhe, Boost, Handänderungen am Thermostat werden erkannt
- Fenster/Türen aus dem Raum oder Erkennung per Temperatursturz, offene Raumverbünde (z. B. Küche–Wohnzimmer, Stiege)
- Heizsaison-Schalter, Sommerpause, Kälteausgleich, lernendes Vorheizen, Schutz vor Überheizen, Sonnenseiten mit Wetterprognose
- Anwesenheit mit Heimkehr-Erkennung (GPS/Ankunftszeit), Urlaub (geplant oder über eigenen Helfer)
- Freie Tage (Workday-Sensor oder Kalender) → Heizzeiten eines anderen Wochentags
- Heizzeiten als Backup auf Sonoff/Aqara (mit Bestätigung), Ventilschutz außerhalb der Heizsaison
- Schalter „Heizkörper entlüften“: alle Ventile für 15 Minuten ganz offen
- Raumsensor-Temperatur ans Thermostat senden oder Thermostat automatisch kalibrieren

**Übersicht & Grundriss**
- Startseite mit Zustand des Hauses, Hinweisen und Kacheln für Räume, Heizsystem, Heizöl, Klimaanlagen und Sonnenstrom
- Eigener Grundriss je Etage (als Datei laden): Räume nach Temperatur eingefärbt, heizende Heizkörper und laufende Klimaanlagen animiert
- Heizkörper und Klimaanlagen direkt im Grundriss verschieben, drehen und in der Länge anpassen
- Der Grundriss bleibt in deinem Home Assistant, er ist nicht Teil dieses Repositorys

**Heizkessel (optional, nur lesend)**
- Liest einen Öl-Heizkessel über den CAN-Bus. Getestet mit Olymp/RegelStar mit Elfatherm E6, über [olymp-can-mqtt](https://github.com/pongratz01/olymp-can-mqtt)
- Seite „Heizsystem“: gezeichnete Anlage mit Kessel, Speicher, Holzofen, Mischer, Pumpe, Warmwasser und Bedienmodul (Betriebsart, Heiz-/Absenkbetrieb)
- Brennerzeit, Starts und Pumpenzeit je Tag; Öl direkt aus der Brennerlaufzeit
- Empfohlene Heizzeiten für das Bedienmodul, abgeleitet aus den Heizplänen der Räume, und ein Hinweis, wenn Räume auf den Heizkreis warten
- Meldungen bei Kesselfehler, Mischer-Alarm oder wenn die Kesseldaten ausbleiben; Erinnerung „Holz nachlegen“, wenn der Holzofen ausbrennt (nicht nachts)
- SmartHeat verstellt am Kessel nichts

**Heizöl**
- Tank-Sensoren (z. B. Oilfox) und Tankgröße: Füllstand in Prozent, wie viel nachgefüllt werden kann, Verbrauch pro Tag, Nachfüllungen, Kosten, Verbrauch je Heizgradtag, Reichweite mit Wettervorhersage, Erinnerung
- Mit Kesseldaten: Öl aus Brennerminuten × Liter je Stunde, laufend mit dem Tank-Sensor abgeglichen
- Oilfox misst einmal am Tag zur selben Uhrzeit. Deshalb zählt SmartHeat die Brennerminuten genau bis zum Messzeitpunkt (`lastMeasurement`), nicht bis Mitternacht. Beide Seiten vergleichen so denselben Zeitraum.

**Klimaanlagen & Sonnenstrom**
- Klimaanlagen (Wärmepumpe) heizen zu, wenn es günstiger als Öl ist, oder mit PV-Überschuss; Heizkörper werden dabei abgesenkt
- Kein Zuheizen, solange der Holzofen heizt (Holz ist günstiger)
- Heizfenster je Wochentag (z. B. nicht vor 07:30 und nicht nach 21:00, am Wochenende anders), Mindestlauf- und Pausenzeiten
- Echte Leistung und Verbrauch aus den Sensoren der Geräte
- Heizstab (Shelly) mit Sonnenstrom, Grenzen nach Speichertemperatur
- Speicher im Heizschrank mit zwei Fühlern: gespeicherte Wärme in kWh, Erkennung „Heizung lädt“, Holz-/Kohleofen, Warnung bei knappem Warmwasser, Legionellenschutz

**Raumklima & Überwachung**
- Lüftungsempfehlung (Feuchte innen/außen, CO₂), Schimmelrisiko (DIN 4108-2)
- Sensor-Check (erreichbar, Lebenszeichen je Gerät, plausibel, Batterie), Fallback auf Thermostat-Temperatur
- „Heizkörper wird nicht warm“ (nur wenn das Thermostat auch erreichbar ist), „Thermostat antwortet nicht“ mit automatischer Nachfrage, Hinweis auf langsam aufheizende Räume (hydraulischer Abgleich)
- Warnung „Fenster offen – es regnet/schneit“, Vorschlag zum Ein-/Ausschalten der Heizsaison

**Bedienung & Benachrichtigungen**
- Panel komplett auf Deutsch, auch am Handy; Einstellungen in Tabs mit Suche; Dashboard-Karten für Räume (`custom:smartheat-room-card`) und das Heizsystem (`custom:smartheat-system-card`)
- Benachrichtigungen an Gruppen/Handys, nur an Personen zu Hause. Abwesende bekommen sie bei Ankunft, wenn sie noch aktuell sind.
- Seite „Meldungen“: alle verschickten Benachrichtigungen der letzten 30 Tage, auch am Handy gelöschte – mit Messwerten und „Für Analyse kopieren“
- **Kritische Benachrichtigungen** für Fehler (z. B. Kesselstörung, Heizkörper bleibt kalt): kommen sofort, auch in der Ruhezeit
- Statistik je Raum und Haus, Wochenbericht, Sprachsteuerung über Assist (Deutsch), Heizplan-Vorschläge aus euren Heimkehrzeiten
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
| `smartheat.bleed` | Heizkörper entlüften: alle Ventile ganz offen (`stop: true` beendet) |

Ereignisse auf dem Bus: `smartheat_event` mit `type`, z. B. `window_open`, `mould_risk`, `oil_low`, `oil_mismatch`, `boiler_error` oder `pv_switch`.

## Dashboard-Karte

```yaml
type: custom:smartheat-room-card
area: wohnzimmer
name: Wohnzimmer   # optional
compact: false     # optional
```

### Heizsystem-Karte

Die gezeichnete Anlage (Kessel, Speicher, Holzofen, Warmwasser, Heizkreis) mit Live-Werten – wie auf der Seite „Heizsystem“:

```yaml
type: custom:smartheat-system-card
title: Heizung      # optional, leer = „Heizsystem“
badges: true        # optional: Zustand oberhalb anzeigen
```

## Sprachbefehle (Assist)

SmartHeat legt `custom_sentences/de/smartheat.yaml` an. Beispiele:
- „Mach das Bad warm“
- „Wie warm ist es in der Werkstatt?“
- „Wie läuft die Heizung?“
- „Wir fahren in den Urlaub“

## Hinweise

- **Tado V1/V2/V3/V3+ über die Cloud**: Seit 2026 gibt es ein Tageslimit (ohne Auto-Assist ca. 100 Anfragen). SmartHeat zählt seine Befehle, spart kleine Korrekturen ein und kann Tado in ruhigem Takt selbst abfragen. V3/V3+ lassen sich zusätzlich lokal über HomeKit einbinden, tado X über Matter – dann ohne Limit.
- **Aqara E1** meldet nicht, ob es heizt – SmartHeat schätzt es aus Soll/Ist.
- **Sonoff TRVZB** mit Backup läuft im Modus `auto`.
- **Benachrichtigungsgruppen**: unterstützt werden Gruppen aus der `configuration.yaml` (`notify: - platform: group`).
- **Versionen**: Jede Version wird automatisch als GitHub-Release veröffentlicht (Änderungen in `custom_components/smartheat/CHANGELOG.md`).

## Entwicklung

```bash
pip install pytest-homeassistant-custom-component
pytest
```

SmartHeat wird mit Unterstützung von Claude (Anthropic) entwickelt.

## Lizenz

[MIT](LICENSE) – Copyright (c) 2026 pongratz01
