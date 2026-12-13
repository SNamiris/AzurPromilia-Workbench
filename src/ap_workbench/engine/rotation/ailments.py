"""Single-target periodic damage shared by authored skills and chance-based passives."""

from dataclasses import dataclass
from math import inf
from typing import TYPE_CHECKING

from ...domain.combat import CombatantState, DamageTrack
from ...domain.common import Element
from ...domain.rotation import ActiveBuffView

if TYPE_CHECKING:
    from .timeline import _Context


@dataclass(frozen=True)
class DotRule:
    name: str
    duration: int
    layers: int
    interval: int = 1
    element: Element = Element.NONE
    end_mult: float = 0


# Formula 116 reads target.ELEMENT_LAYERS[H] once per pulse. The fog (500602035)
# and generic poison (14001) use distinct H values. Bleed (14003) uses the same rule.
DOTS = {
    "poison": DotRule("中毒", 30, 9),
    "fog_poison": DotRule("幽幽雾气·中毒", 30, 9),
    "burn": DotRule("燃烧", 16, 1, element=Element.FIRE),
    "bleed": DotRule("裂伤", 30, 3),
    "curse": DotRule("诅咒", 10, 1, interval=2, end_mult=0.12),
}


@dataclass
class Layer:
    effect: str
    context: "_Context"
    event_kind: str
    attacker: CombatantState
    mult: float
    poise: float
    track: DamageTrack
    due: float
    until: float
    stacks: int = 1


class Ailments:
    def __init__(self):
        self.layers: list[Layer] = []

    def has(self, effect):
        return any(layer.effect == effect or (effect == "poison" and layer.effect == "fog_poison")
                   for layer in self.layers)

    def signature(self, now):
        return tuple((v.effect, v.context, v.event_kind, v.attacker, v.mult, v.poise, v.track, v.stacks,
                      round(v.due - now, 9), round(v.until - now, 9)) for v in self.layers)

    def views(self, now, timed):
        for layer in self.layers:
            yield ActiveBuffView(
                id=f"dot:{layer.effect}", name=DOTS[layer.effect].name,
                source=f"{layer.context.unit[0]} 号位·{layer.context.action}",
                stat_channel=layer.effect, stage="special", value=layer.mult, stacks=layer.stacks,
                remaining_sec=max(0, layer.until - now) if timed else None, op="CARRIED",
            )

    def apply(self, now, effect, context, event_kind, attacker, mult, poise, track):
        rule = DOTS[effect]
        due = round(now + rule.interval, 9)
        old = next((layer for layer in self.layers if layer.effect == effect), None)
        if old is not None:
            if rule.layers > 1:
                # DotDamageElement.Combine extends the existing instance even
                # at cap. Its original tick count and attacker are retained.
                old.stacks = min(old.stacks + 1, rule.layers)
                old.until = max(old.until, round(now + rule.duration, 9))
                return
            # A replacement keeps the clock, without firing a curse finisher.
            self.layers.remove(old)
            due = old.due
        self.layers.append(Layer(effect, context, event_kind, attacker, mult, poise, track,
                                 due, round(now + rule.duration, 9)))

    def next_time(self):
        return min((min(v.due, v.until) for v in self.layers), default=inf)

    def pulses(self, now):
        for layer in self.layers.copy():
            rule = DOTS[layer.effect]
            if layer.due == now:
                yield layer, layer.mult * layer.stacks, False
                layer.due = round(layer.due + rule.interval, 9)
            if layer.until == now:
                if rule.end_mult:
                    yield layer, rule.end_mult, True
                self.layers.remove(layer)
