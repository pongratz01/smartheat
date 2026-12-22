# SmartHeat – Änderungen

## 0.29.1

- Kein falsches „Thermostat antwortet nicht“ mehr bei Thermostaten, deren Werte sich gerade nicht ändern (z. B. Werkstatt konstant auf 10 °C). Home Assistant speichert unveränderte Werte nicht neu, deshalb sah SmartHeat keine Antwort – obwohl das Thermostat jede Anfrage beantwortet hat. SmartHeat hört jetzt direkt bei Zigbee2MQTT mit: jede Nachricht des Geräts zählt als Lebenszeichen.
- Sonoff mit Notfall-Zeitplan: SmartHeat hat im Modus „auto“ zusätzlich die Temperatur geschrieben. Das schaltet das Sonoff auf „heat“ (manuell), und SmartHeat hat es alle 15 Minuten wieder auf „auto“ gestellt – ein ständiges Hin und Her. Jetzt: „auto“ nur, solange der Heizplan gilt (die Temperatur kommt dann aus dem Zeitplan am Gerät), sonst (Boost, Abwesenheit, Bremse) „heat“ mit Temperatur. Übernimmt das Gerät „auto“ nicht oder zeigt sein Zeitplan eine andere Temperatur, bleibt SmartHeat nach drei Versuchen bei „heat“.

## 0.29.0

- Neue Seite **„Meldungen“** im Panel: alle Benachrichtigungen, die SmartHeat verschickt hat – auch wenn sie am Handy gelöscht wurden. Mit Uhrzeit, Text, ob kritisch, an wen sie ging, wer sie später bei der Heimkehr bekam und welche nicht mehr zugestellt wurde (mit Grund, z. B. „Grund war vorbei, bevor jemand heimkam“). Unter „Details“ die Messwerte, die zur Meldung geführt haben. Filter nach „Kritisch“ und Raum.
- **„Für Analyse kopieren“** legt eine Meldung samt Messwerten in die Zwischenablage (oder alle gefilterten auf einmal) – zum Weitergeben, wenn eine Meldung unplausibel wirkt.
- Gespeichert werden die letzten 30 Tage (höchstens 300 Meldungen). Zusätzlich landet jede Meldung im Logbuch von Home Assistant und in der Diagnose-Datei.

## 0.28.5

- Kein falsches „Heizkörper wird nicht warm“ mehr, wenn das Thermostat selbst schon (fast) seine Solltemperatur misst. Ein Tado direkt am Heizkörper meldet dann zwar „heizt“, öffnet aber nur noch ein wenig – der Raum wird langsam warm, ein Fehler ist das nicht. Gezählt wird nur noch ein Thermostat, das heizt und selbst noch mindestens 0,5 K unter seinem Sollwert misst.
- Neu: **Thermostat misst wärmer als der Raum – ausgleichen.** Misst das Thermostat mehr als der Raumfühler (z. B. Tado 21 °C, Netatmo 20 °C), stellt SmartHeat es um den Unterschied höher, damit der Raum wirklich warm wird – in 0,5-K-Schritten, höchstens 2 K, nur alle 30 Minuten neu (schont das Tado-Tageslimit); wird der Raum zu warm, nimmt SmartHeat den Ausgleich wieder zurück. Nicht bei Thermostaten mit externem Fühler oder automatischer Kalibrierung. Abschaltbar unter Einstellungen → Sensor-Check.

## 0.28.4

- Aqara E1: Die eingebaute Ventilerkennung („Valve detection“) meldet oft fälschlich ein Problem, wenn ein Raum langsam warm wird – z. B. nach der Nachtabsenkung. SmartHeat prüft den Heizkörper selbst (Temperatur am Ventil) und hält die Ventilerkennung jetzt ausgeschaltet: Alle 30 Minuten wird nachgesehen und sie bei Bedarf wieder ausgeschaltet. Abschaltbar unter Einstellungen → Sensor-Check („Aqara: Ventilerkennung ausgeschaltet halten“).

## 0.28.3

- **Aqara „Problem“ (Ventilerkennung) wird erkannt:** Meldet ein Aqara-Thermostat 20 Minuten lang ein Problem, kommt statt „Heizkörper wird nicht warm“ eine eigene Meldung „Thermostat meldet ein Ventilproblem“ – mit Uhrzeit, Temperatur am Ventil und was zu tun ist. SmartHeat startet dabei automatisch eine neue Kalibrierung („Calibrate“, höchstens einmal am Tag; abschaltbar unter Einstellungen → Sensor-Check). Ist das Problem 30 Minuten weg, ist alles wieder normal. Hinweis auch im Panel beim Raum.
- Korrektur zu 0.28.2: Gerätetemperatur am Ventil und „Problem“ werden jetzt auch gefunden, wenn Zigbee2MQTT sie – wie üblich – als eigene Entitäten am Gerät anlegt (vorher nur als Attribut des Thermostats).

## 0.28.2

- „Heizkörper wird nicht warm“ genauer: Das Aqara E1 misst am Ventil selbst eine Temperatur (Gerätetemperatur). Liegt sie deutlich über der Raumtemperatur (≥ 8 K), kommt heißes Wasser an – der Heizkörper ist warm, der Raum heizt nur langsam. Dann gibt es keine Meldung mehr. Kommt doch eine, nennt sie den Wert am Ventil, und wenn das Thermostat selbst ein Ventilproblem meldet (Ventilerkennung), den Hinweis „neu kalibrieren“.
- Aqara E1: Zigbee2MQTT kann seine Werte nicht auf Anfrage lesen. SmartHeat schickt dem E1 daher keine Nachfrage mehr und beurteilt die Verbindung nur nach seinen eigenen Meldungen („antwortet nicht“ nach 2 Stunden Funkstille, Meldung nach 3 Stunden).

## 0.28.1

- Panel und Dashboard-Karten nach langer Zeit im Hintergrund: statt „SmartHeat konnte nicht geladen werden: [object Object]“ erscheint kurz „Verbindung zu Home Assistant wird wiederhergestellt …“, und SmartHeat lädt von selbst neu, sobald die Verbindung zurück ist (auch beim Zurückwechseln in den Tab). Nach einer Unterbrechung werden die Werte frisch geholt, damit nichts Veraltetes stehen bleibt.

## 0.28.0

- **Thermostat antwortet nicht:** SmartHeat prüft jetzt, ob sich ein Thermostat überhaupt noch meldet. Nach einer Stunde Funkstille fragt es nach (Zigbee2MQTT: Messwert anfordern, sonst Home Assistant aktualisieren lassen), danach alle 30 Minuten. Kommt keine Antwort, gilt die Verbindung als gestört: Dann gibt es **kein „Heizkörper wird nicht warm“** mehr (die Werte des Thermostats wären ja veraltet), sondern nach 2 Stunden einmal die Meldung „Thermostat antwortet nicht“ mit der letzten Meldung und was zu tun ist. Meldet es sich wieder, ist alles wieder normal. Tado über die Cloud wird nicht angefragt (Tageslimit).
- **Holz nachlegen** (Kessel über olymp-can-mqtt ab 0.6): Brennt der Holzofen aus, kommt eine Erinnerung – nur an Personen, die zu Hause sind; wer heimkommt, bekommt sie nachträglich, auch wenn inzwischen der Ölbrenner übernommen hat (dann mit passendem Text). Nicht nachts: 22:00–05:30 Mo–Fr, 22:00–07:30 Sa/So, an Feiertagen und freien Tagen – nachts wird sie verworfen und auch am Morgen nicht nachgeholt. Zeiten unter Einstellungen → Benachrichtigungen. Anzeige auch im Panel. Neue Kessel-Werte „Brennerstatus“ und „Holz nachlegen“ werden erkannt.
- **Tankgröße** unter Einstellungen → Energie: Füllstand in Prozent (Grafik, Übersicht, Grundriss), „passen noch ~… l hinein“ (bis 95 %, einstellbar) mit ungefähren Kosten, auch in der Meldung „Heizöl wird knapp“. Vorher wurde der Tank fest mit 3.000 l gezeichnet – daher stimmte die Füllfarbe nicht.
- Dashboard-Karte Heizsystem: seitliches Wischen springt nicht mehr zurück. Die Karte baut ihren Rahmen nur noch einmal auf und tauscht bei Aktualisierungen nur die Zeichnung.

## 0.27.0

- Neue Dashboard-Karte `custom:smartheat-system-card`: die gezeichnete Heizungsanlage mit Live-Werten für jedes Home-Assistant-Dashboard – dieselbe Zeichnung wie im Panel. Optional mit Zustandsanzeige darüber und eigenem Titel (Karteneditor).
- Handy: Heizsystem und Grundriss lassen sich wieder seitlich wischen. Vorher hat jede Live-Aktualisierung die Zeichnung neu aufgebaut und an den Anfang zurückgesetzt; jetzt bleibt die Position erhalten, und solange ein Finger auf dem Bildschirm ist, wird nicht neu gezeichnet.
- Holzofen in der Zeichnung: oben der Vorlauf in den Speicher, unten der Rücklauf mit der Umwälzpumpe und seiner Temperatur. Die Pumpe läuft, solange der Kesselregler den Ölbrenner wegen des Holzofens sperrt.
- Kaltwasserleitung am Warmwasser-Wärmetauscher kürzer gezeichnet – sie führt nicht in die Räume.
- Kessel über den CAN-Bus (olymp-can-mqtt ab 0.5): neue Entität „Holzofen heizt“ wird erkannt und für die Holzofen-Erkennung genutzt (genauer als die Ofentemperatur, z. B. für die Klimaanlagen-Sperre). Fühler 0x17 heißt jetzt „Feststoff-Rücklauf“. Kesselfehler: Die Benachrichtigung enthält jetzt den Handlungshinweis des Dienstes statt „Bitte am Bedienmodul nachsehen“; der Hinweis steht auch auf der Seite Heizsystem.

## 0.26.0

- Klimaanlagen heizen nicht, solange der Holzofen heizt – die Wärme vom Holz kostet nichts. Gilt für alle Heizarten (günstiger als Öl, Unterstützung, Sonnenstrom); eine laufende Klimaanlage geht sofort aus, auch innerhalb der Mindestlaufzeit. Kühlen bleibt erlaubt. Abschaltbar unter Einstellungen → Klimaanlagen.
- Neu: Heizkörper entlüften. Ein Schalter „Heizkörper entlüften“ in Home Assistant (und ein Knopf unter Einstellungen → Heizzeiten & Saison) öffnet alle Ventile für 15 Minuten ganz – auch in ausgeschalteten Räumen. Vorzeitig beenden über den Schalter oder den Hinweis im Panel; danach heizt jeder Raum wieder nach Plan. Dauer einstellbar, Aktion `smartheat.bleed`.

## 0.25.0

- Grundriss bearbeiten: Klimaanlagen lassen sich jetzt drehen (in 90°-Schritten, ein Pfeil zeigt die Blasrichtung), länger/kürzer machen und zurücksetzen – wie die Heizkörper.
- Ölabgleich mit dem Oilfox über exakt denselben Zeitraum: Der Oilfox misst einmal am Tag zur selben Uhrzeit, der Wert kommt erst später in Home Assistant an. SmartHeat nimmt jetzt den Messzeitpunkt (Oilfox-Sensor „lastMeasurement“, wird automatisch am selben Gerät erkannt oder in Einstellungen → Energie gewählt) und zählt die Brennerminuten genau bis zu diesem Moment – nicht bis Mitternacht und nicht bis zum Eintreffen des Werts.
- Neu: Tabelle „Oilfox gegen Brenner“ je Messung (von Messung zu Messung, gleicher Zeitraum auf beiden Seiten).
- Der geschätzte aktuelle Tankinhalt zieht nur noch das Öl seit der echten Messung ab.
- Hinweis: Die bisher gesammelten Abgleichsdaten (mit der Ankunftszeit statt der Messzeit) werden einmalig verworfen; der Abgleich beginnt neu und braucht wieder mindestens 5 Tage.

## 0.24.0

- Grundriss bearbeiten per Drag & Drop: unter Grundriss „Heizkörper & Klimaanlagen verschieben“.
  - Heizkörper und Klimaanlagen mit Finger oder Maus an die richtige Stelle ziehen.
  - Antippen wählt aus, dann drehen, länger, kürzer oder löschen.
  - Raum antippen, um dort einen Heizkörper hinzuzufügen.
  - Speichern nicht vergessen. Geht auch ohne geladene Grundriss-Datei (Kachel-Ansicht).
- Startseite:
  - Die Etagen-Knöpfe am Grundriss schalten sofort um. Vorher wirkte der Klick erst beim nächsten Öffnen, deshalb erschien jedes Mal eine andere Etage.
  - Beim Öffnen wird immer das Erdgeschoss gezeigt.
- Neue Kessel-Werte eingebunden:
  - Betriebsart des Bedienmoduls (Automatik, Tag, Nacht, Sommer, Bereitschaft)
  - Heizbetrieb oder Absenkbetrieb
  - wirksamer Raum-Soll inklusive Drehknopf
- So nutzt SmartHeat die neuen Werte:
  - Bedienmodul auf Bereitschaft oder Sommer: Der Heizkreis gilt als aus, und es kommt ein Hinweis.
  - Absenkbetrieb: Es kommt kein Fehlalarm „Heizkörper wird nicht warm“. Im Raum steht, dass der Heizkreis abgesenkt ist.
  - Die Heizbetriebs-Zeiten werden aus Heizbetrieb/Absenkung gelernt statt aus der Pumpe. So erkennt SmartHeat genauer, wenn Räume schon vor Beginn des Heizbetriebs warm sein wollen.
- Heizsystem:
  - In der Zeichnung steht, ob die Warmwasser-Ladung frei oder durch das Zeitprogramm gesperrt ist (Warmwasser-Soll des Kessels 10 °C = aus).
  - Das Bedienmodul ist mit Betriebsart und Heiz- oder Absenkbetrieb zu sehen.
  - Der Hinweis „Warmwasser-Soll Bedienmodul ≠ Kessel“ ist entfernt: Bei Heizkreis 2 gilt nur der Wert am Kessel.
  - Fühler 0x17 heißt jetzt „Feststoff-Zulauf“.
- Statistik:
  - „Heizdauer im ganzen Haus“ zeigt jetzt, wie lange mindestens ein Raum geheizt hat, höchstens 24 h. Vorher war es die Summe aller Räume (z. B. 60 h).
  - Neu ist die Brennerlaufzeit pro Tag.
  - Die Summe gibt es weiter als „Heizzeit aller Räume zusammengezählt“, mit Erklärung.
  - Der Hinweis „Heute … geheizt“ auf der Räume-Seite und der Haus-Sensor zählen jetzt ebenfalls die echte Zeit.

## 0.23.0

- Neue Startseite „Übersicht“: oben ein farbiges Band mit dem Wichtigsten in einem Satz (grün = alles gut, orange = heizt auf / Fenster offen, rot = Problem), dazu Außen-, Innen- und Kesseltemperatur. Darunter Hinweise und Kacheln:
  - Räume: kleine Thermometer-Liste mit Ziel-Markierung.
  - Heizsystem: Kessel, Speicher als Füllstand, Holzofen, Vorlauf.
  - Heizöl: Tank, heute, Monat, Reichweite, Oilfox-Abgleich.
  - Klimaanlagen: Zustand, Leistung gerade, kWh heute.
  - Sonnenstrom.
  - Ein Grundriss je Etage zum Umschalten.
- Neue Seite „Grundriss“: alle Etagen gezeichnet.
  - Räume in der Farbe ihrer Temperatur, mit Ist, Ziel und Feuchte.
  - Heizkörper an ihrer Stelle; heizen sie, sind sie orange und es steigt Wärme auf.
  - Fenster offen: blau gestrichelter Rahmen.
  - Klimaanlagen an der Wand mit aktueller Leistung.
  - Heizraum mit Kessel und Brenner, Tankraum mit Ölstand.
  - Antippen öffnet den Raum.
- Der Grundriss wird als Datei geladen und nur im eigenen Home Assistant gespeichert, nicht im öffentlichen Code. Ohne Datei erscheinen die Räume als Kacheln je Etage.
- Heizsystem: neue Karte „Regler-Einstellungen & Zähler“ mit Heizkurve, Heizgrenzen, Raum- und Absenk-Soll und Warmwasser-Soll des Bedienmoduls (mit Hinweis, wenn der Kesselregler einen anderen Wert nimmt). Dazu Kessel-Anforderung, Fühler 0x17, Brennerstunden, Starts und Öl gesamt sowie die Uhrabweichung der Heizung.
- Die Navigation lässt sich auf dem Handy seitlich wischen.

## 0.22.0

- Kritische Benachrichtigungen: Fehler und kritische Meldungen kommen als kritische Benachrichtigung der Home-Assistant-App. Auf dem iPhone mit Ton trotz Lautlos und Fokus, auf Android über den Alarm-Kanal. Alles andere kommt wie bisher normal.
- Welche Meldungen kritisch sind, lässt sich unter Benachrichtigungen ankreuzen. Vorbelegt: Kessel meldet einen Fehler, Mischer reagiert nicht, keine Daten vom Kessel, Heizkörper wird nicht warm.
- Kritische Meldungen kommen sofort, auch in der Ruhezeit und auch an Empfänger, die gerade nicht zu Hause sind.
- Neuer Knopf „Kritisch testen“ je Gerät und Gruppe. Bei Gruppen bekommt jedes Handy die kritische Variante.

## 0.21.0

- Neue Seite „Heizsystem“ (oben neben „Energie“): gezeichnete Anlage mit allen Werten auf einen Blick.
  - Heizschrank mit Kesselschaltfeld: Anzeige der Kesseltemperatur und Lämpchen für Brenner, Pumpe, Warmwasser, Holz, Heizstab und Störung.
  - 220-l-Speicher in den Farben seiner Temperatur oben und unten, mit kWh und Heizstab.
  - Ölkessel mit Brennerflamme, Mischer mit Fahrrichtung, Heizkreispumpe, Warmwasser-Wärmetauscher.
  - Holzofen links mit Flammen, wenn er brennt.
  - Haus mit Raumtemperatur und Vorlauf, Warmwasser-Zapfstelle, Öltank mit Füllstand, Außenthermometer.
- Leitungen sind nach Wassertemperatur eingefärbt. Wo gerade Wasser fließt, bewegen sich die Linien (Pumpe, Brenner oder Holzofen an).
- Darunter: Laufzeiten heute (Ölbrenner, Holzofen, Heizstab, Mischer) und die Kessel-Karte.
- Auf dem Handy lässt sich die Zeichnung seitlich wischen und bleibt lesbar.

## 0.20.0

- Klimaanlagen heizen nur noch zu eigenen Heizzeiten je Wochentag. Standard ist 07:30–21:00 an allen Tagen, Samstag und Sonntag lassen sich anders einstellen. Ein Ende nach Mitternacht ist möglich (z. B. Samstag bis 00:30).
- Am Ende der Heizzeit schaltet SmartHeat die Klimaanlage sofort aus, auch vor Ablauf der Mindestlaufzeit. Die Heizkörper übernehmen.
- Nachts startet die Klimaanlage nicht, auch nicht „günstiger als Öl“ oder zum Mithelfen.
- Ferien- und Feiertage verwenden die Zeiten ihres Profiltags (z. B. Samstag).
- Bei der Anlage steht „Nachtruhe – heizt frühestens ab … Uhr wieder“.
- Kühlen im Sommer ist davon nicht betroffen (eigene Einstellung „Nachts kühlen“).

## 0.19.0

- Öl aus der Brennerlaufzeit: Mit angebundenem Kessel rechnet SmartHeat den Ölverbrauch minutengenau aus der Brennerzeit (Düse 0,50 gph ≈ 2,26 l/h, einstellbar). Tagesverbrauch, Monat, Verbrauch je Gradtag und Prognose werden damit gleichmäßig statt in Tagessprüngen.
- Gegencheck mit dem Oilfox: Bei jeder Oilfox-Messung (einmal täglich) merkt sich SmartHeat die Brennerzeit. Über mindestens 5 Tage und 25 l vergleicht es Oilfox-Verbrauch und Brennerrechnung. Bei Übereinstimmung (±25 %) stimmt es die Liter je Brennerstunde darauf ab. Sonst bleibt der eingetragene Wert, es kommt die Meldung „Ölrechnung passt nicht zum Tankstand“ und die Öl-Karte zeigt den Unterschied. Fehlen Kesseldaten im Zeitraum, gibt es kein Urteil.
- Tankstand zwischen zwei Oilfox-Messungen: letzte Messung minus Brenneröl seither, damit auch „Reicht noch“ genauer.
- Empfohlene Heizzeiten für das Bedienmodul (Kessel-Karte): aus allen Raum-Heizzeiten in SmartHeat inklusive Vorheizen und Nachtabsenkung, je Wochentag. Pausen unter 1,5 Stunden werden zusammengefasst, höchstens 3 Zeiten pro Tag. Mit Angabe, welcher Raum Beginn und Ende bestimmt, und Vergleich mit der tatsächlichen Laufzeit des Heizkreises.

## 0.18.0

- Kessel eingebunden (Olymp H220 über CAN-Bus, Dienst olymp-can-mqtt). SmartHeat findet die Entitäten selbst und liest nur, am Kessel wird nichts verstellt.
- Neue Karte „Kessel“ (Energie): Brenner, Heizkreis, Kessel-, Vorlauf- und Warmwasser-Temperatur (Ist/Soll), Außen, Holzofen, Brennerzeit heute (Heizkreis / nur Speicher-Warmwasser), Starts, Öl heute, Mischerfahrten.
- Brennerzeit gemessen statt geschätzt: Die Speicher-Karte zeigt „Heute geladen“ aus der echten Brennerlaufzeit.
- Außentemperatur vom Kessel als Ersatz, wenn der eigene Außensensor fehlt (vor der Wettervorhersage).
- Holzofen: Der Feststoffkessel-Fühler des Reglers wird automatisch verwendet, wenn kein eigener Sensor eingetragen ist.
- Keine Fehlalarme „Heizkörper wird nicht warm“ mehr, solange die Heizkreispumpe aus ist (Zeitprogramm am Bedienmodul).
- Bei den Räumen steht, wenn der Heizkreis gerade aus ist, ab wann er meist läuft.
- SmartHeat lernt die Laufzeit des Heizkreises. Wollen die Räume regelmäßig früher warm werden, kommt ein Hinweis mit einer vorgeschlagenen Startzeit für das Bedienmodul.
- Neue Meldungen: Mischer reagiert nicht, Fehlermeldung des Kessels, keine Daten vom Kessel (30 min). Sie gehen an alle, die „Heizkörper wird nicht warm“ bekommen. Einzeln abschaltbar.

## 0.17.0

- Klimaanlagen mit echten Stromwerten: SmartHeat findet Leistungssensor und Stromzähler am Gerät selbst (Midea: „Echtzeit-Leistung“ und „Gesamtenergieverbrauch“). Beide lassen sich auch von Hand wählen.
- Gemessene Leistung beim Heizen: Nach 20 Minuten Heizbetrieb ersetzt der gemessene Durchschnitt den eingetragenen Schätzwert, für Sonnenstrom-Überschuss und Kosten.
- Täglicher Stromverbrauch je Klimaanlage, getrennt nach Heizen, mit Sonne, Kühlen, „von Hand“ und Bereitschaft, mit Kosten. Die Tabelle zeigt die letzten 7 Tage.
- Bei jeder Anlage steht die aktuelle Leistung und der Verbrauch von heute.
- Schutz vor falsch skalierten Zählern (bei Midea bekannt): Passt der Zähler nicht zu den Leistungswerten, rechnet SmartHeat mit der Leistung.

## 0.16.9

- Wohnzimmer zeigte „Klimaanlage heizt – günstiger als Öl“, obwohl die Klimaanlage aus war (Pause, weil der Raum warm genug war). Jetzt steht dort „Klimaanlage macht Pause – Raum warm genug“, auch im Verlauf. Ob „heizt“ angezeigt wird, hängt nur noch vom echten Zustand des Geräts ab.

## 0.16.8

- Sensor-Check: Sensoren, die es in Home Assistant nicht mehr gibt (z. B. Luftfeuchte des alten Tado nach dem Wechsel auf Sonoff), haben jetzt einen Knopf „Aus diesem Raum entfernen“.
- Bei „Selbst auswählen“ erscheinen gelöschte Sensoren als „existiert nicht mehr“ und lassen sich abhaken.

## 0.16.7

- Aqara E1 / Sonoff: „Raumfühler verwenden“ und der Temperaturwert werden jetzt getrennt gesendet. Vorher kamen beide in einer Nachricht, und das Thermostat verwarf den Wert. Es regelte dann auf einen alten Wert und heizte nicht.
- Thermostat zeigt trotz „extern“ längere Zeit etwas anderes als den gesendeten Wert: SmartHeat sendet den Wert erneut und aktiviert nach 20 Minuten den Raumfühler neu.
- Raumsensor kurz nicht erreichbar (Neustart, Netatmo-Cloud): Der letzte Wert wird bis zu 90 Minuten gehalten, statt sofort die Temperatur direkt am Heizkörper zu verwenden.
- Raumsensor länger weg: Der Raum nimmt die Temperatur offen verbundener Räume (z. B. Küche ← Vorraum/Wohnzimmer). Erst danach kommt der Wert des Thermostats.
- Im Raum steht jetzt, woher die Raumtemperatur gerade kommt.
- Nach einem Neustart melden sich Zigbee-Thermostate etwas später zurück. Ihr gespeicherter Wert gilt nicht mehr als Handeingriff (Werkstatt „Hand 9 °C“).
- Klimaanlage „günstiger als Öl“: Macht die Anlage nur ihre normale Pause, bleibt der Heizkörper unten. Er springt nicht mehr bei jeder Pause auf 21 °C und wieder zurück (weniger Öl, weniger Tado-Befehle). Er übernimmt, sobald der Raum 0,5 °C unter Soll fällt.
- Thermostate mit Fühler am Heizkörper dienen nicht mehr als Vergleich für „Raumsensor unplausibel“.
- Die Diagnose enthält jetzt alle Sensorwerte, Sensorprobleme und die Fühler-Auswahl der Thermostate.

## 0.16.6

- Bereit für Home Assistant 2026.12: Die Klima-Entitäten nutzen die neuen Temperatur-Eigenschaften (native_…). Die Warnungen im Protokoll verschwinden.
- Funktioniert weiterhin auch mit älteren Home-Assistant-Versionen.

## 0.16.5
- **Behoben: Aqara E1 heizt nicht, weil es am Heizkörper misst** (z. B. WC: Thermostat 22,4 °C, Raum 16,9 °C). SmartHeat erkennt das jetzt, zeigt „Thermostat heizt nicht – misst … am Heizkörper“ und bietet mit einem Klick an, die Raumtemperatur an das Thermostat zu senden.
- **Raumtemperatur senden ist robuster:** Fällt das Thermostat (z. B. nach Batteriewechsel oder Neustart) auf seinen eigenen Fühler zurück („Sensor: internal“), stellt SmartHeat es sofort wieder auf „external“ – und zur Sicherheit stündlich.
- **Behoben: Schalter bei den Thermostat-Optionen** („Raumtemperatur an das Thermostat senden“, „Temperatur-Korrektur automatisch“) ließen sich nicht mehr ausschalten.

## 0.16.4
- **Lüften mit Blick nach draußen verfeinert:** SmartHeat rechnet jetzt aus, wie feucht der Raum nach dem Lüften wäre (mit Außentemperatur und Außenfeuchte). Bringt Lüften kaum etwas (z. B. mild und feucht), kommt keine Empfehlung mehr, sondern der Hinweis „Lüften bringt gerade wenig“.
- **Warnung für kühle Räume im Sommer** (Keller, Werkstatt): Ist die Außenluft so warm und feucht, dass sie an den kühlen Wänden kondensieren würde, rät SmartHeat vom Lüften ab.
- Die Lüften-Empfehlung nennt jetzt das erwartete Ergebnis, z. B. „Danach etwa 45 %“.

## 0.16.3
- **Behoben: Im Verlauf stand „Sonnenstrom“, obwohl die Klimaanlage nur heizte, weil sie günstiger als Öl ist.** Das hat jetzt einen eigenen Eintrag: „Klimaanlage heizt (günstiger als Öl)“.
- **Behoben: Heizkörper wurden auch dann zurückgenommen, wenn die Klimaanlage gerade gar nicht lief** (z. B. in der Pause zwischen zwei Läufen). Jetzt nur noch, solange sie wirklich heizt.

## 0.16.2
- **Behoben: Klimaanlage piepste fast dauernd.** Die Anlage stellt nur ganze Grad ein; SmartHeat schickte z. B. 20,7 °C, las 21 °C zurück und schickte jede Minute erneut. Jetzt wird auf die Schrittweite der Anlage gerundet, während des Laufs fast nichts mehr geschickt (Sollwert nur bei ≥ 1 °C Änderung, höchstens alle 30 Minuten), Mindestlaufzeit 30 und Mindestpause 20 Minuten.
- **Behoben: „wird gerade von Hand bedient“, obwohl niemand etwas gemacht hat** – Folge derselben Rundung.
- **Behoben: Klimaanlage heizte, obwohl die Räume schon wärmer als das Ziel waren.** „Günstiger als Öl“ schaltet jetzt nur ein, wenn die Räume mindestens 0,3 °C unter dem Ziel sind, und aus, wenn sie 0,3 °C darüber sind.
- **Fühler unter der Decke:** Die Anlage misst oben deutlich mehr als im Raum (z. B. 26,5 statt 21,5 °C) und lief deshalb gar nicht. SmartHeat misst den Unterschied beim Einschalten und schlägt ihn auf den Sollwert auf (oder fester Zuschlag pro Anlage).
- **Signalton:** Wird eine Anlage eingeschaltet – von SmartHeat oder per Fernbedienung –, schaltet SmartHeat ihren „Signalton“-Schalter wieder aus (wird automatisch am Gerät gefunden).
- Eine Anlage, die nicht von SmartHeat eingeschaltet wurde, bleibt unangetastet und wird auch so angezeigt.

## 0.16.1
- **Lüften nicht mehr lästig:** „Genug gelüftet“ kommt erst, wenn die Werte im Raum wirklich passen – SmartHeat rechnet aus, wie feucht der Raum nach dem Aufwärmen sein wird (und prüft CO₂). Kühlt der Raum zu stark ab oder bringt längeres Lüften nichts mehr, kommt „Bitte Fenster schließen“.
- Nach dem Lüften gibt es eine Ruhezeit (Standard 2 Stunden), weil Wände und Möbel noch Feuchte abgeben. Eine Empfehlung muss außerdem 15 Minuten anhalten, und es gibt höchstens 4 pro Raum und Tag (beides einstellbar unter Einstellungen → Allgemein → Raumklima).
- Im Raum unter „Raumklima“ sieht man während des Lüftens, wie weit es schon ist.

## 0.16.0
- **Klimaanlagen pro Stockwerk** (Einstellungen → Klimaanlagen): Eine Anlage versorgt mehrere Räume, SmartHeat nimmt deren Durchschnittstemperatur.
- **Heizen auch ohne Sonnenstrom:** „mithelfen, wenn die Heizkörper es nicht schaffen“ (z. B. bei großer Kälte oder nach der Nachtabsenkung) oder „heizen, wenn günstiger als Öl“ – SmartHeat vergleicht laufend Strom- und Ölpreis mit der Effizienz bei der aktuellen Außentemperatur. Die Heizkörper gehen dann zurück.
- **Kühlen im Sommer:** Ist die Heizsaison aus, kühlt die Anlage ab einer einstellbaren Temperatur – wenn jemand zu Hause ist, mit Sonnenstrom auch vorab. Offene Fenster stoppen sie, nachts optional nicht.
- Wer die Klimaanlage selbst bedient, hat Vorrang: SmartHeat hält sich dann 3 Stunden raus.

## 0.15.0
- **Knöpfe in den Benachrichtigungen:** direkt am Handy antworten – „Kein Fenster offen“, „Doch jemand da“, „Komme nicht heim“, „Heizsaison einschalten/beenden“.
- **Gäste-Modus:** „Gäste da?“ auf der Startseite (bis morgen 8 Uhr), optional über einen eigenen Schalter oder die Aktion `smartheat.guest_mode`. Dann wird nicht abgesenkt, auch wenn von euch niemand da ist.
- **Wer braucht die Wärme?** Statistik mit dem Anteil jedes Raums an der Heizzeit – grob umgelegt auf Heizöl und Kosten.

## 0.14.0
- **Behoben: Heimweg falsch erkannt** – wer in der Nähe herumfährt (z. B. Zustellung), löste „Heimweg erkannt“ aus. Die Schätzung braucht jetzt mindestens 10 Minuten und 2 km stetige Annäherung, fährt die Person wieder weg, hört das Vorheizen sofort auf. Neu: pro Person „Nur nach Entfernung“.
- **Behoben: „Thermostat steht auf 13,0 °C statt 13,0 °C“** – der Sonoff schaltete selbst von „Automatik“ auf „Heizen“; das gilt nicht mehr als Fehler, die Meldung nennt jetzt den echten Unterschied.
- Hinweis am Thermostat, wenn SmartHeat absichtlich weniger schickt, damit das Ventil schon zu ist (gegen Überheizen).
- **Verlauf pro Raum:** was SmartHeat zuletzt gemacht hat und warum (Raum → Statistik).
- **Diagnose-Download** in Home Assistant (Geräte & Dienste → SmartHeat → ⋮ → Diagnose herunterladen) – hilft bei der Fehlersuche.

## 0.13.0
- **Verbundene Räume:** Räume ohne Tür dazwischen (z. B. Vorraum – Küche – Wohnzimmer) oder über eine offene Stiege verbunden. Ist die Haustür oder ein Fenster offen, macht die Heizung auch in den offen verbundenen Räumen Pause. Unter Einstellungen → Räume.
- Warnung, wenn offen verbundene Räume sehr unterschiedliche Temperaturen haben sollen – die Thermostate arbeiten sonst gegeneinander.
- **Fußbodenheizung, die immer läuft:** SmartHeat lernt, wie warm der Raum allein dadurch bleibt, und zeigt Heizzeiten, die darunter liegen und nichts bewirken.

## 0.12.0
- **Echte Versionsnummern:** Jede neue Version erscheint als Release auf GitHub – HACS zeigt jetzt z. B. „v0.12.0“ statt einer Commit-Nummer, mit diesen Versionshinweisen.
- **Tado für alle Generationen:** V1, V2, V3 und V3+ über die Tado-Cloud sowie lokal (V3/V3+ über HomeKit, tado X über Matter) werden erkannt.
- **Tado-Tageslimit:** Ohne Auto-Assist erlaubt Tado nur rund 100 Anfragen pro Tag. SmartHeat zählt seine Befehle, spart kleine Korrekturen ein und kann Tado in ruhigem Takt selbst abfragen.
- Tado kehrt nach einer Änderung zu seinem eigenen App-Zeitplan zurück – das gilt nicht mehr als „von Hand verstellt“.
- **Was ist neu:** Nach einem Update zeigt SmartHeat einmal kurz, was sich geändert hat.

## 0.11.0
- Jeder Raum lernt, wie stark sein Heizkörper nachheizt, und schließt das Ventil entsprechend früher – gegen Überheizen.
- Höchsttemperatur je Raum (auch für Boost, Drehen am Thermostat, Sonnenstrom).
- Knopf „Kein Fenster offen“ beendet die Pause nach einem Temperatursturz.
- Statistik „Nicht zu warm“; Anwesenheits-Verlauf immer sichtbar.

## 0.10.1
- Behoben: Thermostate standen nach dem Heimkommen auf „von Hand“ (verspätete Zigbee-Meldungen, Aqara-Ersatzzeitplan).
- Behoben: „Zurück zum Plan“ hatte manchmal keine Wirkung.
- Behoben: Anwesenheit sprang hin und her („Niemand zu Hause“/„Willkommen zurück“).

## 0.10.0
- Einstellungen in Tabs mit Suche.
- Regenwarnung bei offenem Fenster, Vorschlag zum Ein-/Ausschalten der Heizsaison, Ölprognose aus der Wettervorhersage.

## 0.9.1
- Pufferspeicher mit Warmwasser-Wärmetauscher (Olymp HS220), optionaler Holz-/Kohleofen.

## 0.9.0
- Speicher mit zwei Temperaturfühlern (oben/unten): Wärmeinhalt, Heizstab-Grenzen, Warmwasser-Warnung.
- Behoben: Haus-Sensoren konnten direkt nach dem Start ausfallen.

## 0.8.0
- Erste Version auf GitHub: Heizöl (Oilfox), Sonnenstrom (Heizstab, Klimaanlagen), Profile, Etagen, Sprachsteuerung, Sicherung und vieles mehr.
