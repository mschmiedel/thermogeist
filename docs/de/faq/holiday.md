# Urlaub

[English](../../en/faq/holiday.md) | **Deutsch**

## Was du siehst

Aktueller Grund: **Urlaub**

## Was es bedeutet

Der Zentralmodus des Hauses steht auf *Urlaub*. Der Raum zielt auf seinen Sollwert minus die
Urlaubsabsenkung (Attribut `setback_k`), aber nicht unter die Untergrenze (`floor_c`). `until`
zeigt, wann der Urlaub endet. Hat jemand im Urlaub an einem Thermostat des Raums gedreht, zeigt
`manual` den Wert: Er gilt bis zum Urlaubsende ([Details](../holiday.md)).

## Was du prüfen kannst

1. **Zentralmodus** und **Urlaub bis** beim Haus-Gerät.
2. **Wiederaufheizen ab** zeigt, wann die Räume wieder aufheizen.

## Was du tun kannst

- Früher zurück? Stell den Zentralmodus auf *Automatisch*.
- Bei der Ankunft nicht warm genug? Erhöhe beim Haus-Gerät **Urlaub: Vorlaufzeit Aufheizen**.
