# SPDX-License-Identifier: MIT
"""Tell calls of Home Assistant automations from those of people (spec OVR-013).

A missing user is not enough: voice satellites, HomeKit and Alexa may come without one, too.
Every automation run announces its context instead, and passes it on to the services and
scripts it calls.
"""

from __future__ import annotations

from collections import OrderedDict

from homeassistant.components.automation import EVENT_AUTOMATION_TRIGGERED
from homeassistant.const import ATTR_NAME
from homeassistant.core import CALLBACK_TYPE, Context, Event, HomeAssistant, callback

# OVR-013: runs remembered; plenty for automations with long delays, without growing forever.
REMEMBERED_RUNS = 1000


class AutomationWatcher:
    """Remembers the contexts of the last automation runs."""

    def __init__(self, hass: HomeAssistant) -> None:
        self._hass = hass
        self._runs: OrderedDict[str, str] = OrderedDict()

    @callback
    def async_start(self) -> CALLBACK_TYPE:
        return self._hass.bus.async_listen(EVENT_AUTOMATION_TRIGGERED, self._on_triggered)

    @callback
    def _on_triggered(self, event: Event) -> None:
        self._runs[event.context.id] = str(event.data.get(ATTR_NAME, ""))
        while len(self._runs) > REMEMBERED_RUNS:
            self._runs.popitem(last=False)

    def name_of(self, context: Context | None) -> str | None:
        """The automation behind a call, None when no automation made it."""
        if context is None:
            return None
        return self._runs.get(context.id)
