# Urlaub

[English](../../en/faq/holiday.md) | **Deutsch**

## Was du siehst

Aktueller Grund: **Urlaub**

## Was es bedeutet

Der Zentralmodus des Hauses steht auf *Urlaub*. Mit der Urlaubsart *Absenken um* (`kind` shift)
zielt der Raum auf seinen Grundwert minus die Urlaubsabsenkung (`setback_k`), mit *Setzen auf*
(`kind` set) auf die Urlaubstemperatur (`target_c`). Nie unter die Untergrenze (`floor_c`), nie
über seinen eigenen Grundwert. `until` zeigt, wann der Urlaub endet. Eine Temperatur-Korrektur
des Hauses wirkt gerade nicht; `correction_ignored_k` zeigt sie ([Details](../holiday.md)).
Dreht jemand am Thermostat, wird der Grund *Von Hand eingestellt* ([FAQ](manual_override.md)).

## Was du prüfen kannst

1. **Zentralmodus** und **Urlaub bis** beim Haus-Gerät.
2. **Wiederaufheizen ab** zeigt, wann die Räume wieder aufheizen.

## Was du tun kannst

- Ein Raum folgt deiner Automation nicht? Im Urlaub ändert sie den Grundwert, und der Raum bleibt
  davon ausgehend abgesenkt ([Details](../holiday.md#automationen-während-des-urlaubs)).
- Früher zurück? Stell den Zentralmodus auf *Automatisch*.
- Bei der Ankunft nicht warm genug? Erhöhe beim Haus-Gerät **Urlaub: Vorlaufzeit Aufheizen**.
