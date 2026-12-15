# SPDX-License-Identifier: MIT
from datetime import timedelta

from custom_components.thermogeist.core.holiday import Holiday, holiday_layers
from custom_components.thermogeist.core.target import (
    Layer,
    LayerKind,
    LayerSource,
    apply_layers,
)

BASE = 21.0


def away(setback_k: float) -> Holiday:
    return Holiday(until=None, setback_k=setback_k, floor_c=15.0, preheat=timedelta(hours=24))


def test_layers_apply_in_order() -> None:
    """Scenario: SCN-TGT-001"""
    holiday = apply_layers(BASE, holiday_layers(BASE, away(4.0)))
    assert holiday.target_c == 17.0
    assert [s.changed for s in holiday.steps] == [True, False, False]

    fixed = apply_layers(
        BASE,
        (
            Layer(LayerSource.HOLIDAY, LayerKind.SHIFT, -4.0),
            Layer(LayerSource.HOLIDAY, LayerKind.SET, 16.0),
            Layer(LayerSource.FLOOR, LayerKind.MIN, 15.0),
        ),
    )
    assert fixed.target_c == 16.0
    assert [s.result_c for s in fixed.steps] == [17.0, 16.0, 16.0]
    assert [s.changed for s in fixed.steps] == [True, True, False]

    floored = apply_layers(BASE, holiday_layers(BASE, away(8.0)))
    assert floored.target_c == 15.0
    assert floored.steps[1].changed


def test_chain_explained() -> None:
    """Scenario: SCN-TGT-002"""
    layers = holiday_layers(BASE, away(4.0))
    assert apply_layers(BASE, layers).explained() == (
        "21 → holiday -4 K = 17 → floor ≥ 15 = 17 → own_setpoint ≤ 21 = 17"
    )
    manual = apply_layers(BASE, (*layers, Layer(LayerSource.MANUAL, LayerKind.SET, 19.0)))
    assert manual.explained().endswith("→ manual 19 = 19")
    assert manual.target_c == 19.0
    assert apply_layers(BASE, ()).explained() == "21"
    assert apply_layers(BASE, ()).as_data() == []
