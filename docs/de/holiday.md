# Urlaub

[English](../en/holiday.md) | **Deutsch**

Mehrere Tage weg? Stell das Haus auf *Urlaub*. Die Räume kühlen ein paar Grad ab, und
Thermogeist heizt sie rechtzeitig wieder auf, damit das Haus warm ist, wenn du zurückkommst.

## Warum erst ab mehreren Tagen

Ein Haus kühlt langsam aus. An einem Arbeitstag verliert ein gut gedämmtes Haus nur wenige
Zehntel Grad. Ein paar Stunden Absenken sparen deshalb fast nichts – mit einer Wärmepumpe kann
das schnelle Wiederaufheizen sogar mehr kosten. Über mehrere Tage kühlt das Haus wirklich aus,
und jedes Grad weniger spart für diese Zeit grob 5–6 % Heizenergie.

## So geht es

1. Setz beim Haus-Gerät **Urlaub bis** auf Tag und Uhrzeit deiner Rückkehr (optional).
2. Stell den **Zentralmodus** auf *Urlaub*.

Das Logbuch des Hauses sagt dann, was passiert, z. B. *Urlaub bis 2027-01-05 00:00: Räume 4 K
tiefer, nicht unter 15 °C; Aufheizen ab 2027-01-04 00:00*.

Das ist alles. Ohne Enddatum dauert der Urlaub, bis du den Zentralmodus wieder auf
*Automatisch* stellst. Liegt *Urlaub bis* in der Vergangenheit, wenn du *Urlaub* wählst, wird
es ignoriert und gelöscht. **Urlaub: kein Enddatum** löscht es jederzeit.

## Was die Räume tun

Jeder Raum zielt auf seinen Grundwert minus die **Urlaubsabsenkung** (4 K), aber nicht unter die
**Untergrenze** (15 °C) und nie über seinen eigenen Grundwert:

| Raum | Sollwert | Im Urlaub |
|---|---|---|
| Bad | 22 °C | 18 °C |
| Wohnzimmer | 21 °C | 17 °C |
| Schlafzimmer | 17 °C | 15 °C (Untergrenze) |
| Abstellraum | 12 °C | 12 °C (eigener Sollwert) |

Lieber überall dieselbe Temperatur? Stell **Urlaub: Art** auf *Setzen auf*: Dann zielt jeder
Raum auf die **Urlaubstemperatur** (16 °C), wieder nicht unter die Untergrenze und nie über seinen
eigenen Grundwert – eine Abstellkammer mit 12 °C bleibt bei 12 °C.

Die [Temperatur-Korrektur](rooms.md#alle-räume-auf-einmal-korrigieren) des Hauses (z. B. aus
deiner Wetter-Automation) wirkt nicht, solange das Urlaubsziel gilt: Dann entscheidet allein der
Urlaub. Ab Beginn des Aufheizens wirkt sie wieder.

Die Untergrenze hält kühle Räume trocken: Unter etwa 15 °C werden kalte Außenwände feucht, und
Schimmel kann wachsen. Der Frostschutz (7 °C) schützt nur vor Frost.

Ein offenes Fenster schließt das Ventil weiterhin. Deine Thermostate zeigen das Urlaubsziel im
Display, und die Klima-Entität des Raums in Home Assistant zeigt es auch. Ihr Attribut
`base_setpoint` zeigt den Grundwert, der nach dem Urlaub wieder gilt, `active_reason`, warum das
Ziel so ist, und `target_explained`, wie es zustande kommt, z. B. `21 → holiday -4 K = 17 → floor ≥ 15 = 17 → own_setpoint ≤ 21 = 17`: Jeder Schritt
nennt seine Quelle (`holiday` = Urlaub, `floor` = Untergrenze, `own_setpoint` = eigener
Sollwert, `manual` = [Übersteuerung](rooms.md#übersteuerungen)) und das Ergebnis danach.

## Zurückkommen

Um die **Vorlaufzeit Aufheizen** vor dem Ende zielen die Räume wieder auf ihren Sollwert:
24 h bei einer Wärmepumpe (sie heizt langsam mit niedrigem Vorlauf auf, das ist effizient),
8 h bei einem Kessel, 4 h bei Elektro-Direktheizung. Der Sensor **Wiederaufheizen ab** zeigt,
wann das beginnt. Am Ende geht der Zentralmodus von selbst auf *Automatisch* zurück, und das
Logbuch vermerkt es – auch wenn Home Assistant in dem Moment aus war.

## Auch die Wärmepumpe absenken

Thermogeist regelt nur die Räume; es schreibt nie an deine Wärmepumpe oder deinen Kessel. Werden
nur die Räume abgesenkt, liefert der Wärmeerzeuger weiter den vollen Vorlauf: Die Ventile
drosseln, es wird kaum Wärme abgenommen, und eine Wärmepumpe schaltet ständig ein und aus
(taktet).

Senk deshalb auch die Heizkurve ab. Dafür hat das Haus den Binärsensor **Urlaubsabsenkung
aktiv**: an, solange das Urlaubsziel gilt, aus, sobald das Aufheizen beginnt – nicht erst am
Ende, damit deine Wärmepumpe beim Aufheizen wieder den vollen Vorlauf hat. Attribute:
`setback_k`, `until`, `preheat_from`.

Beispiel für eine Panasonic Aquarea mit HeishaMon, deren Zonen-Offset den Vorlauf verschiebt
(beide Entitäts-IDs und deinen normalen Offset anpassen; hier +1 K):

```yaml
automation:
  - alias: "Wärmepumpe: Urlaubsabsenkung"
    triggers:
      - trigger: state
        entity_id: binary_sensor.home_urlaubsabsenkung_aktiv
    actions:
      - action: number.set_value
        target:
          entity_id: number.heishamon_zone_1_offset
        data:
          value: "{{ -3 if trigger.to_state.state == 'on' else 1 }}"
```

Wie viel tiefer? −4 K am Vorlauf sind ein vorsichtiger Start. Ein Haus, dessen Räume von 21 auf
17 °C fallen, braucht bei 0 °C außen grob 5–7 K weniger Vorlauf. Taktet die Wärmepumpe immer
noch viel, geh weiter runter; fallen Räume unter ihr Urlaubsziel, weniger weit.

## Am Thermostat drehen während des Urlaubs

Jemand schaut nach dem Haus, oder du kommst früher zurück und drehst am Thermostat – oder
stellst den Raum in Home Assistant ein? Display und Klima-Entität zeigen beide das Urlaubsziel,
und was du einstellst, ist eine [Übersteuerung](rooms.md#übersteuerungen): auf 19 °C gedreht
heizt der Raum auf 19 °C, auf 10 °C gedreht bleibt er bei 10 °C. Der Grundwert ändert sich
nicht. Die Übersteuerung endet, wenn das Aufheizen beginnt; ab dann gilt wieder der Grundwert.
Das Logbuch vermerkt beides.

Was **nach** dem Urlaub gelten soll, änderst du am **Grundwert** des Raums.

## Automationen während des Urlaubs

Solange das Urlaubsziel gilt, **können Automationen es über die Klima-Entität des Raums nicht übersteuern**.
Sonst würde eine Automation, die stündlich Temperaturen setzt, zum Beispiel nach dem Wetter, die
Absenkung zur nächsten vollen Stunde beenden, ohne dass du es merkst.

| Wer die Temperatur stellt | Solange das Urlaubsziel gilt | Ab Beginn des Aufheizens und außerhalb des Urlaubs |
|---|---|---|
| Du, in der App oder am Dashboard | gilt (Übersteuerung) | gilt (Übersteuerung) |
| Sprachassistent | gilt (Übersteuerung) | gilt (Übersteuerung) |
| Jemand dreht an einem Thermostat, das über das Ventil geregelt wird | gilt (Übersteuerung) | gilt (Übersteuerung) |
| Eine Automation, auch über ein Skript | **ignoriert** | gilt (Übersteuerung) |
| Ein Wandtaster, der über eine Automation läuft | **ignoriert** | gilt (Übersteuerung) |
| Eine Automation, die die Klima-Entität des **Thermostats selbst** stellt (Regelung über das Ventil) statt die des Raums | gilt – sieht aus wie Drehen am Rad | gilt (Übersteuerung) |
| Node-RED, AppDaemon und andere eigene Werkzeuge | gilt – wird nicht als Automation erkannt | gilt (Übersteuerung) |

**So merkst du es:** Im Logbuch des Raums steht zum Beispiel *Automation „Wetter“ wollte 21 °C;
ignoriert, weil das Urlaubsziel gilt* – einmal pro Raum und Automation in einem Urlaub, nicht jede
Stunde. Der aktuelle Grund bleibt *Urlaub*.

**Was Automationen weiterhin können:**

- Den **Grundwert** ändern. Im Urlaub verschiebt er auch das Ziel des Raums: Bei *Absenken um* 4 K
  bedeutet ein Grundwert von 22 °C statt 21 °C, dass 18 °C statt 17 °C gelten. Außerdem beendet er
  eine Übersteuerung des Raums.
- Die **Temperatur-Korrektur** ändern. Sie wirkt nicht während des Urlaubsziels, aber sobald das
  Aufheizen beginnt.
- Den **Zentralmodus** ändern, zum Beispiel um den Urlaub zu beenden.

**Was du tun kannst**

- Automation, die Temperaturen setzt: Lass sie stattdessen den
  [Grundwert oder die Temperatur-Korrektur](rooms.md#übersteuerungen) schreiben.
- Node-RED, AppDaemon: Pausiere den Ablauf, solange **Urlaubsabsenkung aktiv** an ist.
- Ein Raum ist trotz Urlaub warm? Sieh dir seinen aktuellen Grund an. Steht dort *Von Hand
  eingestellt*, drück **Übersteuerung beenden**.

## Einstellungen

Alle beim Haus-Gerät unter *Konfiguration*, wie die anderen Regelwerte:

| Einstellung | Vorgabe | Bereich |
|---|---|---|
| Urlaub: Art | *Absenken um* | *Absenken um* (die Absenkung) oder *Setzen auf* (die Urlaubstemperatur) |
| Urlaubsabsenkung | 4 K | 0–8 K |
| Urlaub: Temperatur | 16 °C | 7–20 °C |
| Urlaub: Untergrenze | 15 °C | 7–20 °C |
| Urlaub: Vorlaufzeit Aufheizen | Wärmepumpe 24 h, Kessel 8 h, Elektro 4 h | 0–72 h |

Ist das Haus bei der Ankunft nicht warm genug, erhöhe die Vorlaufzeit.
