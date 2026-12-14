# SPDX-License-Identifier: MIT
"""How a room's target comes about: base plus layers (spec RUL-060, RUL-061)."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum
from typing import Any


class LayerKind(StrEnum):
    """The only three things a layer can do (RUL-060)."""

    SHIFT = "shift"
    SET = "set"
    MIN = "min"
    MAX = "max"


class LayerSource(StrEnum):
    """Where a layer comes from; stable identifiers for attributes."""

    HOLIDAY = "holiday"
    FLOOR = "floor"
    OWN_SETPOINT = "own_setpoint"
    MANUAL = "manual"
    """OVR-003: set by hand, until the next change."""
    CORRECTION = "correction"
    """RUL-062: the house correction, e.g. from a weather automation."""
    LIMITS = "limits"
    """RUL-062: the room setpoint range."""


# RUL-062: the result stays within the range of the base setpoint (OVR-012).
TARGET_MIN_C = 5.0
TARGET_MAX_C = 30.0
CORRECTION_MAX_K = 5.0


def correction_layers(base_c: float, correction_k: float) -> tuple[Layer, ...]:
    """RUL-062: shift by the house correction; a limit only if the result leaves the range."""
    if correction_k == 0:
        return ()
    layers = [Layer(LayerSource.CORRECTION, LayerKind.SHIFT, correction_k)]
    shifted = base_c + correction_k
    if shifted < TARGET_MIN_C:
        layers.append(Layer(LayerSource.LIMITS, LayerKind.MIN, TARGET_MIN_C))
    elif shifted > TARGET_MAX_C:
        layers.append(Layer(LayerSource.LIMITS, LayerKind.MAX, TARGET_MAX_C))
    return tuple(layers)


@dataclass(frozen=True, slots=True)
class Layer:
    source: LayerSource
    kind: LayerKind
    value: float


@dataclass(frozen=True, slots=True)
class Step:
    layer: Layer
    result_c: float
    changed: bool
    """False for a limit that was not reached or a shift by 0."""


@dataclass(frozen=True, slots=True)
class TargetChain:
    base_c: float
    steps: tuple[Step, ...]

    @property
    def target_c(self) -> float:
        return self.steps[-1].result_c if self.steps else self.base_c

    def explained(self) -> str:
        """RUL-061: e.g. ``21 → holiday -4 K = 17 → floor ≥ 15 = 17``."""
        parts = [_number(self.base_c)]
        for step in self.steps:
            parts.append(f"{_layer_text(step.layer)} = {_number(step.result_c)}")
        return " → ".join(parts)

    def as_data(self) -> list[dict[str, Any]]:
        """RUL-061: the steps as attribute data."""
        return [
            {
                "source": step.layer.source.value,
                "kind": step.layer.kind.value,
                "value": step.layer.value,
                "result": step.result_c,
                "changed": step.changed,
            }
            for step in self.steps
        ]


def apply_layers(base_c: float, layers: Iterable[Layer]) -> TargetChain:
    """Apply the layers in the given order to the base."""
    value = base_c
    steps: list[Step] = []
    for layer in layers:
        result = _apply(value, layer)
        steps.append(Step(layer, result, result != value))
        value = result
    return TargetChain(base_c, tuple(steps))


def _apply(value: float, layer: Layer) -> float:
    match layer.kind:
        case LayerKind.SHIFT:
            return value + layer.value
        case LayerKind.SET:
            return layer.value
        case LayerKind.MIN:
            return max(value, layer.value)
        case LayerKind.MAX:
            return min(value, layer.value)


def _layer_text(layer: Layer) -> str:
    match layer.kind:
        case LayerKind.SHIFT:
            sign = "+" if layer.value >= 0 else "-"
            return f"{layer.source.value} {sign}{_number(abs(layer.value))} K"
        case LayerKind.SET:
            return f"{layer.source.value} {_number(layer.value)}"
        case LayerKind.MIN:
            return f"{layer.source.value} ≥ {_number(layer.value)}"
        case LayerKind.MAX:
            return f"{layer.source.value} ≤ {_number(layer.value)}"


def _number(value: float) -> str:
    return f"{value:g}"
