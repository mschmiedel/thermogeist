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

Das ist alles. Ohne Enddatum dauert der Urlaub, bis du den Zentralmodus wieder auf
*Automatisch* stellst. Liegt *Urlaub bis* in der Vergangenheit, wenn du *Urlaub* wählst, wird
es ignoriert und gelöscht. **Urlaub: kein Enddatum** löscht es jederzeit.

## Was die Räume tun

Jeder Raum zielt auf seinen Sollwert minus die **Urlaubsabsenkung** (4 K), aber nicht unter die
**Untergrenze** (15 °C) und nie über seinen eigenen Sollwert:

| Raum | Sollwert | Im Urlaub |
|---|---|---|
| Bad | 22 °C | 18 °C |
| Wohnzimmer | 21 °C | 17 °C |
| Schlafzimmer | 17 °C | 15 °C (Untergrenze) |
| Abstellraum | 12 °C | 12 °C (eigener Sollwert) |

Die Untergrenze hält kühle Räume trocken: Unter etwa 15 °C werden kalte Außenwände feucht, und
Schimmel kann wachsen. Der Frostschutz (7 °C) schützt nur vor Frost.

Ein offenes Fenster schließt das Ventil weiterhin. Deine Thermostate zeigen das Urlaubsziel im
Display. Die Klima-Entität des Raums in Home Assistant zeigt weiter den Sollwert, den du
eingestellt hast – den, der nach dem Urlaub wieder gilt. Ihre Attribute `effective_target`
und `active_reason` zeigen, was gerade gilt.

## Zurückkommen

Um die **Vorlaufzeit Aufheizen** vor dem Ende zielen die Räume wieder auf ihren Sollwert:
24 h bei einer Wärmepumpe (sie heizt langsam mit niedrigem Vorlauf auf, das ist effizient),
8 h bei einem Kessel, 4 h bei Elektro-Direktheizung. Der Sensor **Wiederaufheizen ab** zeigt,
wann das beginnt. Am Ende geht der Zentralmodus von selbst auf *Automatisch* zurück, und das
Logbuch vermerkt es – auch wenn Home Assistant in dem Moment aus war.

## Am Thermostat drehen während des Urlaubs

Jemand schaut nach dem Haus, oder du kommst früher zurück und drehst am Thermostat? Sein
Display zeigt das Urlaubsziel, also gilt, worauf du drehst, **bis zum Urlaubsende** als Ziel
des Raums: auf 19 °C gedreht heizt der Raum auf 19 °C, auf 10 °C gedreht bleibt er bei 10 °C.
Der Raum-Sollwert ändert sich nicht und gilt wieder, sobald das Aufheizen beginnt. Das Logbuch
vermerkt es.

Eine Änderung in Home Assistant (Klima-Entität des Raums) ändert den Raum-Sollwert selbst; er
gilt nach dem Urlaub.

## Einstellungen

Alle beim Haus-Gerät unter *Konfiguration*, wie die anderen Regelwerte:

| Einstellung | Vorgabe | Bereich |
|---|---|---|
| Urlaubsabsenkung | 4 K | 0–8 K |
| Urlaub: Untergrenze | 15 °C | 7–20 °C |
| Urlaub: Vorlaufzeit Aufheizen | Wärmepumpe 24 h, Kessel 8 h, Elektro 4 h | 0–72 h |

Ist das Haus bei der Ankunft nicht warm genug, erhöhe die Vorlaufzeit.
