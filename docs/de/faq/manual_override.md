# Von Hand eingestellt

[English](../../en/faq/manual_override.md) | **Deutsch**

## Was du siehst

Aktueller Grund: **Von Hand eingestellt**

## Was es bedeutet

Jemand hat die Temperatur dieses Raums von Hand eingestellt: an der Klima-Entität des Raums,
per Sprache (`source` `ha`) oder am Thermostat gedreht (`source` `device`). Der Raum zielt
genau auf diesen Wert (`value`), bis zur nächsten Änderung: bis sich sein Grundwert oder der
Plan ändert, zum Beispiel wenn sich die Temperatur-Korrektur des Hauses ändert, ein Urlaub beginnt oder das Aufheizen vor seinem Ende. Ist dieser
Zeitpunkt vorher bekannt, steht er in `until` ([Details](../rooms.md#übersteuerungen)).

## Was du prüfen kannst

1. Das Logbuch: wer es wann eingestellt hat.
2. Den **Grundwert** des Raums: der gilt nach der Übersteuerung.

## Was du tun kannst

- Sofort zurück zum Plan? Drück **Übersteuerung beenden** am Raum oder stell die Klima-Entität
  auf den Planwert.
- Den Wert dauerhaft? Stell ihn stattdessen als **Grundwert** des Raums ein.
- Eine Automation setzt ständig Übersteuerungen? Lass sie den **Grundwert** schreiben statt der
  Klima-Entität. Solange das Urlaubsziel gilt, werden ihre Werte ignoriert
  ([Details](../holiday.md#automationen-während-des-urlaubs)).
