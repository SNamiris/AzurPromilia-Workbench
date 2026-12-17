"""Run the shared rotation clock, state machine, event queue, and RNG."""

import re
from collections import defaultdict
from dataclasses import dataclass, field, replace
from heapq import heapify, heappop, heappush
from math import inf, isfinite
from random import Random

from ...domain.combat import CombatantState, DamageSpec
from ...domain.common import Element, Profession
from ...domain.effects import BuffSpec, ConversionSpec, Stage3ModifierPool
from ...domain.rotation import (
    ActiveBuffView,
    AnnotatedStep,
    BreakSummary,
    EnemyStepView,
    HeroStepView,
    KiboStepView,
    ParallelEventRecord,
    PoiseView,
    RotationSummary,
    SkippedCombo,
    StepSettlement,
    StepSnapshot,
    UnitDamageShare,
)
from ...domain.stats import CD_SKILL, ELEM_TAG_MAP
from ...precision import bankers_round, bp_to_f32, f32, f32_add, f32_div, f32_mul, f32_sub
from ..combat import enemy, reactions, settlement
from ..stats import stage3
from .actions import action_category, action_duration
from .ailments import DOTS, Ailments
from .legality import LegalityCheck, cooldown_duration

ELEMENTS = tuple(element for element in Element if element != Element.NONE)
MARK_CAP = 5
ENEMY = (0, False)
MIAOMIAO_COMBO = "miaomiao_combo"
MIAOMIAO_GRADE_2 = "miaomiao_combo_grade_2"

def _time(start, offset):
    # Timeline ordering uses decimal seconds. Combat values stay single precision.
    return round(start + float(offset), 9)


def _grade_value(values, grade):
    eligible = [(int(key), value) for key, value in values.items() if int(key) <= grade]
    return max(eligible, key=lambda item: item[0], default=(0, None))[1]


@dataclass(frozen=True)
class _Context:
    unit: tuple[int, bool]
    action: str
    element: Element = Element.NONE
    count: int = 0
    starlink: str | None = None
    hit_tags: tuple[str, ...] = ()


@dataclass
class _Buff:
    spec: BuffSpec
    targets: tuple
    stacks: int
    until: float
    owner: tuple
    layer_expirations: tuple[float, ...] = ()
    layer_values: tuple[float, ...] = ()

    def total_value(self):
        if not self.layer_values:
            return f32_mul(self.spec.value, self.stacks)
        total = f32(0)
        for value in self.layer_values:
            total = f32_add(total, value)
        return total


@dataclass
class _Actor:
    name: str
    level: int
    elements: tuple[Element, ...]
    panel: object
    modifiers: object
    actions: dict
    skills: dict
    skill_system: tuple[int, ...] = ()
    grade: int = 0
    cooldowns: dict[int, float] = field(default_factory=dict)
    busy_until: float = 0
    cast_counts: dict[int, int] = field(default_factory=dict)


@dataclass(order=True)
class _Impact:
    t: float
    order: int
    context: _Context = field(compare=False)
    hit: dict | None = field(compare=False, default=None)
    ops: tuple = field(compare=False, default=())
    kind: str = field(compare=False, default="")
    detached: bool = field(compare=False, default=False)
    group: str | None = field(compare=False, default=None)
    cast_id: int | None = field(compare=False, default=None)
    followup: dict | None = field(compare=False, default=None)
    energy: dict | None = field(compare=False, default=None)
    application: tuple[str, dict] | None = field(compare=False, default=None)


class _Timeline:
    def __init__(self, team, config, registry, static, *, damage, check_legality=False):
        self.config, self.registry, self.static = config, registry, static
        self.damage = damage
        self.timed = config.timing_mode == "timed"
        self.t = 0.0
        self.slot = config.initial_slot
        self.combo = 0
        self.previous = None
        self.enemy = enemy.build_enemy(config.enemy, registry)
        self.enemy_base = self.enemy.stats
        self.broken_until = inf
        self.last_poise_hit = 0.0
        self.break_windows = []
        self.spent_combos = set()
        self.executed_combos = {}
        self.skipped_combos = []
        self.pursuit = 0
        self.freeze_until = 0.0
        self.freeze_history = []
        self.ailments = Ailments()
        self.marks = dict.fromkeys(ELEMENTS, 0)
        self.last_mark = Element.NONE
        self.mark_history = {}
        self.mark_threshold_drops = {}
        self.light_ready = inf
        self.buffs = {}
        self.break_buffs = {}
        self.states = defaultdict(dict)
        self.miaomiao_sources = {}
        self.miaomiao_rules = defaultdict(dict)
        self.triggers = defaultdict(list)
        self.trigger_counts = defaultdict(int)
        self.trigger_activations = defaultdict(int)
        self.trigger_ready = defaultdict(float)
        self.distinct_actions = defaultdict(set)
        self.intervals = {}
        self.queue = []
        self.order = 0
        self.random = Random(0)
        self.proc_rolls = 0
        self.mark_random = Random(0)
        self.last_cast = {}
        self.total = 0
        self.last_damage_time = None
        self.break_damage = 0
        self.attribution = defaultdict(int)
        self.transient = []
        self.log = []
        self.parallel = []
        self.settlement = StepSettlement()
        self.first_battle_step = True
        self.action_live = {}

        actions = registry["actions"]
        self.common = actions["common"]
        self.actors = {}
        for slot, (unit, cfg) in enumerate(zip(static.slots, team.slots), 1):
            hero = unit.hero
            hero_row = registry["heroes"]["heroes"][str(hero.hero_id)]
            self.actors[slot, False] = _Actor(
                hero.name, cfg.hero.level, tuple(hero.elements), unit.hero_panel.live, unit.hero_modifiers,
                actions["heroes"].get(str(hero.hero_id), {}), dict(hero.skill_levels),
                tuple(hero_row["forms"][0]["skillSystem"]), grade=cfg.hero.grade,
            )
            if unit.kibo and unit.kibo.in_party:
                kibo = unit.kibo
                data = registry["kibos"]
                row = data["kibos"][str(kibo.pet_id)]
                levels = {entry["skill_id"]: max(1, entry["level"]) for entry in row["small_skills"]}
                learned = max((item["skill_level"] for item in data["skill_unlocks"].get(str(kibo.pet_id), ())
                               if item["pet_level"] <= cfg.kibo.level), default=1)
                levels.update({sid: 1 + kibo.active_skill_bonus for sid in row["signature_skills"]})
                levels.update({entry["skill_id"]: learned for entry in row["break_skills"]})
                pet_key = str(kibo.pet_id)
                self.actors[slot, True] = _Actor(
                    kibo.name, cfg.kibo.level, tuple(map(Element, row["elements"])), unit.kibo_panel.live,
                    kibo.out_modifiers, actions["kibos"].get(pet_key) or actions.get("kibo_fallbacks", {}).get(pet_key, {}),
                    levels,
                )
        self.legality = LegalityCheck(self.actors, registry) if check_legality else None
        self.used_mark_rng = False
        for trigger in static.triggers:
            if not trigger.active:
                continue
            parts = trigger.source.split(":", 3)
            owner = (int(parts[1]), parts[2] == "kibo") if parts[0] == "slot" else None
            condition = trigger.condition or {}
            if trigger.effects and all(isinstance(spec, BuffSpec) and spec.stat_channel in (
                "miaomiao_duration_sec", "miaomiao_true_damage_bonus", "miaomiao_extra_true_hit_atk_ratio",
            ) for spec in trigger.effects):
                for spec in trigger.effects:
                    self.miaomiao_rules[owner][spec.stat_channel] = (spec, trigger)
                continue
            event = trigger.event
            if event == "always_in_combat":
                if condition.get("observe") == "combat_start":
                    event = "combat_start"
                elif condition.get("observe") == "mark_acquired":
                    event = "on_gain_mark"
                elif interval := condition.get("interval_sec"):
                    self.intervals[trigger.id] = (float(interval), float(interval), owner, trigger)
                    continue
                elif "min_marks" in condition and condition.get("persist_below_min_sec"):
                    self.mark_threshold_drops[self._mark_requirement(condition)] = None
            self.triggers[event].append((owner, trigger))

    @property
    def hero(self):
        return self.slot, False

    @property
    def kibo(self):
        return self.slot, True

    def _state(self, unit, key, check_after=0):
        value, expires = self.states[unit].get(key, (0, -inf))
        if self.timed and check_after:
            return value if expires > _time(self.t, check_after) else 0
        return value if self._alive(expires) else 0

    def _alive(self, expires):
        return expires > self.t if self.timed else expires != -inf

    def _miaomiao_source(self, holder):
        source = self.miaomiao_sources.get(holder)
        return source if source is not None and self._state(holder, MIAOMIAO_COMBO) else None

    def _grant_miaomiao(self, owner, duration):
        for holder, source in tuple(self.miaomiao_sources.items()):
            if source == owner:
                self.states[holder].pop(MIAOMIAO_COMBO, None)
                del self.miaomiao_sources[holder]
        if override := self.miaomiao_rules.get(owner, {}).get("miaomiao_duration_sec"):
            duration = override[0].value
        self.miaomiao_sources[owner] = owner
        self.states[owner][MIAOMIAO_COMBO] = 1, _time(self.t, duration)

    def _target_elements(self, target):
        if target == ENEMY:
            return self.enemy.elements
        return self.actors[target].elements if target in self.actors else ()

    def _actor_blueprint(self, unit, name):
        actor = self.actors[unit]
        actions = actor.actions
        action = next((group[name] for state, group in actions.get("state_actions", {}).items()
                       if name in group and self._state(unit, state, group[name].get("startup_sec", 0))), None)
        action = action or actions.get("actions", {}).get(name) or self.common["actions"].get(name)
        if action and (variant := _grade_value(action.get("grade_variants", {}), actor.grade)):
            action = {**action, "full_duration": variant["full_duration"], "cancel_to": variant["cancel_to"],
                      "hits": [*action["hits"], *variant["extra_hits"]]}
        if action and (startup := action.get("startup_sec")):
            hits = []
            for hit in action["hits"]:
                hit = {**hit, "t": _time(startup, hit["t"])}
                if hit.get("detached"):
                    hit["launch_t"] = _time(startup, hit.get("launch_t") or 0)
                hits.append(hit)
            action = {**action, "full_duration": _time(startup, action["full_duration"]), "hits": hits,
                      "cancel_to": {target: _time(startup, t) for target, t in action.get("cancel_to", {}).items()}}
            if action.get("repeat_unit_duration") is not None:
                action["repeat_unit_duration"] = _time(startup, action["repeat_unit_duration"])
        return action

    def _combo_length(self, unit):
        names = self.actors[unit].actions.get("actions", self.common["actions"])
        return max(int(name[1]) for name in names if len(name) == 2 and name[0] == "a" and name[1].isdigit())

    def _targets(self, spec, owner, *, active_hero=None):
        scope = spec.target_scope
        if scope == "enemy":
            return (ENEMY,)
        if scope == "self":
            return (owner,)
        if scope == "active_hero":
            return (active_hero or self.hero,)
        if scope == "partner":
            return ((owner[0], not owner[1]),)
        if scope == "elem_allies":
            elements = {ELEM_TAG_MAP[tag] for tag in spec.tags if tag in ELEM_TAG_MAP}
            return tuple(unit for unit in self.actors if elements.intersection(self.actors[unit].elements))
        if scope.startswith("slot_"):
            return ((spec.slot_index, scope == "slot_kibo"),)
        if scope in ("team_heroes", "team_kibos"):
            return tuple(unit for unit in self.actors if unit[1] == (scope == "team_kibos"))
        return tuple(self.actors)

    def _buff_view(self, active, op):
        spec = active.spec
        expires = active.layer_expirations[0] if active.layer_expirations else active.until
        # The UI displays a per-stack value. Shared stacks can have different grantors.
        value = f32_div(active.total_value(), active.stacks) if active.layer_values else spec.value
        return ActiveBuffView(id=spec.team_unique_key or spec.id, name=spec.name, source=spec.source,
                              stat_channel=spec.stat_channel, stage=spec.stage, value=value, stacks=active.stacks,
                              remaining_sec=max(0.0, _time(expires, -self.t))
                              if self.timed and isfinite(expires) else None, op=op)

    def _apply_buff(self, spec, owner, *, amount=1, suffix=None):
        if spec.stage == "special" and spec.stat_channel == MIAOMIAO_COMBO:
            self._grant_miaomiao(owner, spec.duration_sec)
            return
        targets = self._targets(spec, owner)
        if spec.stage == "special" and spec.stat_channel == "skill_cooldown_delta" and owner[1]:
            # 突发奇想只影响两个自动小技能，保留特技、共用冷却和正在播放的动作。
            actor = self.actors[owner]
            for skill in self._small(actor):
                key = skill["skill_id"]
                remaining = actor.cooldowns.get(key, 0) - self.t
                if remaining > 0:
                    actor.cooldowns[key] = _time(self.t, remaining * max(0, 1 + float(spec.value)))
            return
        if spec.stage == "special" and spec.stat_channel == "skill_cd_reset":
            if self.legality:
                for unit in targets:
                    for action in spec.tags or ("e",):
                        self.legality.reduce_cd(unit, action, 0, self.t, reset=True)
            return
        if self.legality and spec.stage == "special":
            if spec.stat_channel in ("energy_restore", "energy_restore_ratio"):
                for unit in targets:
                    if spec.target_scope != "team" or unit[1] == owner[1]:
                        self.legality.restore(unit, f32_mul(spec.value, amount),
                                              ratio=spec.stat_channel == "energy_restore_ratio")
            if spec.stat_channel == "skill_cd_reduction_sec":
                for unit in targets:
                    for action in spec.tags or ("e",):
                        self.legality.reduce_cd(unit, action, float(spec.value), self.t)
        if spec.target_scope == "elem_allies":
            spec = spec.model_copy(update={"tags": tuple(tag for tag in spec.tags if tag not in ELEM_TAG_MAP)})
        key = (spec.team_unique_key or spec.id, suffix, targets if spec.target_scope in ("self", "partner") else ())
        old = self.buffs.get(key)
        if old and not self._alive(old.until):
            old = None
        stacked = old.stacks if old and spec.stack_rule != "refresh" else 0
        count = min(spec.max_stacks, amount + stacked)
        duration = spec.duration_sec
        if not count:
            return
        end = inf if duration is None else _time(self.t, duration)
        layers = ()
        if spec.independent_duration:
            previous_layers = old.layer_expirations if old else ()
            new_layers = (end,) * min(amount, spec.max_stacks)
            layers = tuple(sorted(previous_layers + new_layers)[-spec.max_stacks:])
            count, end = len(layers), layers[-1]
        values = ()
        if stacked and spec.team_unique_key and spec.max_stacks > 1 and not spec.independent_duration:
            # Reset the shared timer, keep previously resolved values, and replace oldest stacks first.
            prior = old.layer_values or (old.spec.value,) * stacked
            snapshot = (prior + (spec.value,) * min(amount, count))[-count:]
            if any(value != spec.value for value in snapshot):
                values = snapshot
        active = _Buff(spec, targets, count, end, owner, layers, values)
        self.buffs[key] = active
        op = "STACK" if old and count > old.stacks else "REFRESH" if old else "APPLY"
        view = self._buff_view(active, op)
        if op != "REFRESH" or view not in self.transient:
            self.transient.append(view)
        if spec.stage == "special":
            self.log.append(f"{spec.name}：{spec.stat_channel} {float(spec.value):g}")

    def _is_buff_target(self, active, unit, *, active_hero=None):
        if active.spec.target_scope == "active_hero":
            return unit == (active_hero or self.hero)
        return unit in active.targets

    def _named_buffs(self, name, unit):
        return [(key, active) for key, active in self.buffs.items()
                if (self._is_buff_target(active, unit) or unit == active.owner)
                and name in (active.spec.id, active.spec.name, active.spec.notes, active.spec.stat_channel,
                             active.spec.team_unique_key)
                and self._alive(active.until)]

    @staticmethod
    def _mark_requirement(condition):
        elements = tuple(ELEM_TAG_MAP[item] for item in condition.get("any_element_marks") or ())
        return elements, condition["min_marks"]

    def _mark_count(self, elements):
        return max(self.marks[element] for element in elements) if elements else sum(self.marks.values())

    def _conditions(self, condition, ctx, owner, *, target=None):
        if not condition:
            return True
        if isinstance(condition, str):
            return bool(self._state(owner, condition))
        action, category = ctx.action, action_category(ctx.action)
        element = ctx.element.name.lower()
        actions = {action, category}
        if ctx.starlink:
            actions.add("starlink")
        for key, value in condition.items():
            if key == "action" and value not in actions or key == "actions" and not actions.intersection(value):
                return False
            if key == "actor_actions" and not (
                ctx.unit == owner and actions.intersection(value.get("self", ()))
                or ctx.unit == (owner[0], not owner[1]) and actions.intersection(value.get("partner", ()))
            ):
                return False
            if key == "element" and value != element or key == "elements" and element not in value:
                return False
            if key == "target_is_broken" and value != self.enemy.is_broken:
                return False
            if key == "enemy_type" and value != self.enemy.enemy_type:
                return False
            if key == "enemy_element" and ELEM_TAG_MAP[value] not in self.enemy.elements:
                return False
            if key == "hit_tag" and value not in ctx.hit_tags:
                return False
            if key == "target_is_frozen" and value != (self.freeze_until > (self.t if self.timed else 0)):
                return False
            if key == "target_has_ailment" and not self.ailments.has(value):
                return False
            if key == "target_has_dot" and value != (
                bool(self.ailments.layers) or any(item.kind == "fire_burn" for item in self.queue)
            ):
                return False
            if key == "hp_full" and not value:
                return False
            if key == "has_state" and not self._state(owner, value) or key == "not_state" and self._state(owner, value):
                return False
            if key == "miaomiao_combo_holder" and self._miaomiao_source(target) != owner:
                return False
            if key == "state_min" and any(self._state(owner, name) < count for name, count in value.items()):
                return False
            if key == "state_below" and any(self._state(owner, name) >= count for name, count in value.items()):
                return False
            if (key == "hero_grade_min" and self.actors[owner].grade < value
                    or key == "hero_grade_max" and self.actors[owner].grade > value):
                return False
            if key == "marks_consumed" and ctx.count < value:
                return False
            if key == "min_marks":
                elements, minimum = self._mark_requirement(condition)
                if self._mark_count(elements) < minimum:
                    dropped_at = self.mark_threshold_drops.get((elements, minimum))
                    grace = condition.get("persist_below_min_sec")
                    if dropped_at is None or not grace or not self._alive(_time(dropped_at, grace)):
                        return False
            if key == "has_mark" and not self.marks[ELEM_TAG_MAP[value]]:
                return False
            if key == "has_buff" and not self._named_buffs(value, owner):
                return False
            if key == "min_buff_stacks" and any(
                not any(buff.stacks >= minimum for _, buff in self._named_buffs(name, owner))
                for name, minimum in value.items()
            ):
                return False
            if key == "ally_element" and (target is None or ELEM_TAG_MAP[value] not in self._target_elements(target)):
                return False
            if key == "partner_element" and ELEM_TAG_MAP[value] not in self._target_elements((owner[0], not owner[1])):
                return False
            if key == "professions" and self.static.slots[ctx.unit[0] - 1].hero.profession_id not in value:
                return False
            if key == "starlink_type" and ctx.starlink != value or key == "on_field" and value and owner[0] != self.slot:
                return False
            if key == "actor" and value == "active_hero" and ctx.unit != self.hero:
                return False
            if key == "subject" and value in ("damage_receiver", "defender") or key in ("hp_below", "perfect_dodge", "detonates", "target_has"):
                return False
            if key == "after_action":
                prior = self.last_cast.get((ctx.unit, value), -inf)
                if prior == -inf or self.timed and self.t - prior > condition.get("within_sec", inf):
                    return False
            if key == "acquired_elements" and not all(
                item in self.mark_history and (not self.timed or self.t - self.mark_history[item] <= condition["within_sec"])
                for item in value
            ):
                return False
            if key == "buff_stacks_after" and max((item.stacks for item in self.buffs.values()
                                                    if item.owner == owner), default=0) < value:
                return False
        return True

    def _conversion(self, spec, owner, ctx, target=None):
        source = {"self": owner, "kibo": (owner[0], True), "partner": (owner[0], not owner[1]),
                  "target_ally": target or self.hero}[spec.source_owner]
        if source not in self.actors or not self._conditions(spec.condition, ctx, owner, target=target):
            return None
        slot = self.static.slots[source[0] - 1]
        base = slot.kibo.stage1 if source[1] else slot.stage1
        buff = stage3.eval_conversion(spec, self.actors[source].panel, source_stage1=base)
        if spec.target_owner == "target_ally":
            return buff.model_copy(update={"target_scope": "slot_kibo" if target and target[1] else "slot_hero",
                                           "slot_index": (target or self.hero)[0]})
        return buff

    def _trigger(self, trigger, owner, ctx, *, target=None, healed=()):
        condition = trigger.condition or {}
        if not self._conditions(condition, ctx, owner, target=target):
            return
        cooldown_key = condition.get("shared_cooldown", trigger.id)
        if self.t < self.trigger_ready[cooldown_key]:
            return
        limit = condition.get("max_triggers")
        if limit is not None and self.trigger_activations[trigger.id] >= limit:
            return
        if (chance := condition.get("chance")) is not None:
            threshold = bankers_round(f32_mul(chance, 10_000))
            if 0 < threshold < 10_000:
                self.proc_rolls += 1
            if self.random.randrange(10_000) >= threshold:
                return
        for key, increment in (("every_hits", 1), ("every_marks_consumed", ctx.count)):
            if size := condition.get(key):
                count = self.trigger_counts[trigger.id] + increment
                amount, self.trigger_counts[trigger.id] = divmod(count, size)
                if not amount:
                    return
                break
        else:
            amount = 1
        if weights := condition.get("stacks_by_action"):
            amount = weights.get(action_category(ctx.action), 0)
            if not amount:
                return
        if required := condition.get("collect_distinct_actions"):
            seen = self.distinct_actions[trigger.id]
            seen.update(set(required) & {action_category(ctx.action)})
            if len(seen) != len(required):
                return
            if condition.get("reset_on_complete"):
                seen.clear()
        if name := condition.get("reset_interval"):
            # The chosen cast track determines the frame that clears and rearms the owner's charge.
            if self.timed:
                stacks = max((buff.stacks for _, buff in self._named_buffs(name, owner)), default=0)
                delay = condition["reset_frames"][stacks] / condition["frames_per_sec"]
                self._enqueue(_time(self.t, delay), ctx, ops=({"at": "end", "reset_interval": name},), detached=True)
            return
        scale = 1
        if name := condition.get("consume_buff"):
            candidates = self._named_buffs(name, owner)
            available = sum(item.stacks for _, item in candidates)
            needed = condition.get("stacks", available)
            if not needed or available < needed:
                return
            scale = needed if condition.get("scale_by_consumed_stacks") else 1
            for key, active in candidates:
                spent = min(needed, active.stacks)
                consumed = replace(active, stacks=spent, layer_values=active.layer_values[:spent])
                self.transient.append(self._buff_view(consumed, "CONSUME"))
                active.stacks -= spent
                active.layer_expirations = active.layer_expirations[spent:]
                active.layer_values = active.layer_values[spent:]
                needed -= spent
                if not active.stacks:
                    del self.buffs[key]
                if not needed:
                    break
        if self.timed and (cooldown := condition.get("cooldown_sec")):
            self.trigger_ready[cooldown_key] = _time(self.t, cooldown)
        if limit is not None:
            self.trigger_activations[trigger.id] += 1
        effects = trigger.effects
        if condition.get("random_one_effect"):
            self.proc_rolls += 1
            effects = (self.random.choice(effects),)
        for spec in effects:
            if isinstance(spec, ConversionSpec) and (frames := condition.get("pulse_frames")):
                # The field continues after switching. Step mode observes its first application only.
                op = {"at": "end", "conversion": spec}
                for frame in frames if self.timed else (0,):
                    due = _time(self.t, frame / condition["frames_per_sec"])
                    self._enqueue(due, replace(ctx, unit=owner), ops=(op,), detached=True)
                continue
            buff = self._conversion(spec, owner, ctx, target) if isinstance(spec, ConversionSpec) else spec
            if buff is None:
                continue
            if condition.get("recipient") == "active_hero":
                buff = buff.model_copy(update={"target_scope": "slot_hero", "slot_index": self.slot})
            if scale != 1:
                buff = buff.model_copy(update={"value": f32_mul(buff.value, scale)})
            if condition.get("recipient") == "healed_heroes":
                # One heal event, with a separate expiry for each recipient even across different wearers.
                for unit in healed:
                    if not unit[1]:
                        effect = buff.model_copy(update={"target_scope": "slot_hero", "slot_index": unit[0]})
                        self._apply_buff(effect, owner, amount=amount, suffix=unit)
                continue
            if buff.stage == "special" and buff.stat_channel == "freeze":
                self._freeze(buff.value)
                continue
            if buff.stage == "special" and buff.stat_channel in DOTS:
                self._apply_dot(buff.stat_channel, _Context(owner, buff.name), "kibo_dot", buff.value)
                continue
            if buff.stage == "special" and buff.stat_channel == "kibo_followup_atk_ratio":
                # Queue a distinct, element-neutral strike at the same time. It has no cast or energy cost.
                hit = {"mult": buff.value, "poise_mult": condition["poise_mult"], "tags": ("kibo_followup",)}
                self._enqueue(self.t, _Context(owner, buff.name), hit=hit, kind="kibo_followup", detached=True)
                continue
            suffix = ctx.element if condition.get("independent_by") == "mark_element" else None
            self._apply_buff(buff, owner, amount=amount, suffix=suffix)
            if buff.stage == "special" and buff.stat_channel == "heal":
                self._event("on_heal", replace(ctx, unit=owner), target=self.hero, healed=self._targets(buff, owner))
            elif buff.stage == "special" and buff.stat_channel == "shield":
                for recipient in self._targets(buff, owner):
                    self._event("on_shield", replace(ctx, unit=owner), target=recipient)
            elif buff.stage == "special" and buff.stat_channel == "mark_add":
                for tag in buff.tags:
                    if element := ELEM_TAG_MAP.get(tag):
                        self._gain(element, int(buff.value), ctx, emit_apply=trigger.event != "on_apply_mark")

    def _event(self, event, ctx, *, target=None, direct=False, healed=()):
        for owner, trigger in self.triggers[event]:
            condition = trigger.condition or {}
            if condition.get("direct_only") and not direct:
                continue
            owners = (None, ctx.unit)
            if event == "on_shield":
                owners = (target,)
            elif condition.get("target") == "healed_ally":
                owners += (target,)
            if "partner" in condition.get("actor_actions", {}):
                owners += ((ctx.unit[0], not ctx.unit[1]),)
            if (owner not in owners and event not in ("combat_start", "on_break")
                    and condition.get("observe") != "mark_acquired"):
                continue
            self._trigger(trigger, owner or self.hero, ctx, target=target, healed=healed)

    def _persistent(self, target, ctx, *, active_hero=None):
        seen = set()
        for assigned, trigger in self.triggers["always_in_combat"]:
            owner = assigned or self.hero
            condition = trigger.condition or {}
            if self._conditions(condition, ctx, owner, target=target):
                for spec in trigger.effects:
                    buff = self._conversion(spec, owner, ctx, target) if isinstance(spec, ConversionSpec) else spec
                    if buff is not None and target in self._targets(buff, owner, active_hero=active_hero):
                        if key := buff.team_unique_key:
                            if key in seen:
                                continue
                            seen.add(key)
                        yield buff

    def _buffs_for(self, unit, ctx):
        yield from self._persistent(unit, ctx)
        for active in self.buffs.values():
            if self._is_buff_target(active, unit) and self._alive(active.until):
                spec = active.spec
                yield spec if active.stacks == 1 else spec.model_copy(update={"value": active.total_value()})
        if unit != ENEMY:
            for element, count in self.marks.items():
                if count:
                    yield from reactions.MARK_EFFECTS[element](count)
        elif self.pursuit:
            yield BuffSpec(id="pursuit", name="乘胜追击", source="marks", target_scope="enemy",
                           stat_channel="break_direct_dmg_up", stage="stage3_flat",
                           value=f32_mul(self.pursuit, 0.10))

    def _combatant(self, unit, ctx, tags):
        actor = self.actors[unit]
        stats = stage3.eval_stage3(actor.panel, buffs=tuple(self._buffs_for(unit, ctx)), stage2_tagged=actor.modifiers,
                                 active_tags=tags, registry=self.registry)
        return CombatantState(level=actor.level, camp="player", elements=actor.elements, stats=stats)

    def _defender(self, ctx, tags):
        buffs = tuple(self._buffs_for(ENEMY, ctx))
        special = {buff.stat_channel: buff.value for buff in buffs
                   if buff.stage == "special" and stage3.tags_match(buff.tags, tags)}
        override = special.get("broken_damage_multiplier")
        pool = Stage3ModifierPool(overrides={"break_dmg_up": f32_sub(override, 1)}) if override is not None else None
        stats = stage3.eval_stage3(self.enemy_base, pool, buffs, active_tags=tags, registry=self.registry)
        return self.enemy.model_copy(update={"stats": stats, "positive_restraint_override": special.get("restraint_bonus")})

    def _action_ops(self, ops, at, ctx):
        for op in ops:
            if op["at"] != at or not self._conditions(op.get("condition"), ctx, ctx.unit):
                continue
            unit = ctx.unit
            if data := op.get("buff"):
                buff = BuffSpec.model_validate(data)
                if ref := op.get("buff_value_ref"):
                    buff = buff.model_copy(update={"value": f32_mul(buff.value, self._skill_mult(unit, ref))})
                if (caps := op.get("hero_grade_stack_caps")) and not unit[1]:
                    grades = self.static.slots[unit[0] - 1].hero.grades
                    cap = next((caps[str(grade["grade"])] for grade in reversed(grades)
                                if grade["active"] and str(grade["grade"]) in caps), buff.max_stacks)
                    buff = buff.model_copy(update={"max_stacks": cap})
                if op.get("defer_until") == "break":
                    self.break_buffs[unit, buff.id] = (_time(self.t, op.get("window_sec", inf)), buff)
                    continue
                self._apply_buff(buff, unit, amount=op.get("buff_amount", 1))
                if buff.stage == "special" and buff.stat_channel == "mark_add":
                    for tag in buff.tags:
                        if element := ELEM_TAG_MAP.get(tag):
                            self._gain(element, int(buff.value), ctx)
            elif source := op.get("summon_action"):
                self._summon_hits(unit, source)
            elif name := op.get("reset_interval"):
                for key, active in self._named_buffs(name, unit):
                    if active.owner == unit:
                        self.transient.append(self._buff_view(active, "CONSUME"))
                        del self.buffs[key]
                for key, (_, interval, owner, trigger) in self.intervals.items():
                    if owner == unit and any(isinstance(effect, BuffSpec) and effect.stat_channel == name
                                             for effect in trigger.effects):
                        self.intervals[key] = _time(self.t, interval), interval, owner, trigger
            elif buff_id := op.get("buff_clear"):
                for key, active in self._named_buffs(buff_id, unit):
                    if active.owner == unit and active.spec.id == buff_id:
                        self.transient.append(self._buff_view(active, "EXPIRE"))
                        del self.buffs[key]
            elif data := op.get("conversion"):
                spec = ConversionSpec.model_validate(data)
                buff = self._conversion(spec, unit, ctx)
                if buff is not None:
                    if op.get("max_stacks", 1) > 1:
                        buff = buff.model_copy(update={"max_stacks": op["max_stacks"], "stack_rule": "stack"})
                    if op.get("duration_sec") is not None:
                        buff = buff.model_copy(update={"duration_sec": op["duration_sec"]})
                    # A field refreshes the current recipient without taking the previous ally's remaining time.
                    recipient = self.hero if spec.target_owner == "target_ally" and not buff.team_unique_key else None
                    self._apply_buff(buff, unit, amount=op.get("buff_amount", 1), suffix=recipient)
            elif key := op.get("state_clear"):
                self.states[unit].pop(key, None)
            else:
                key = op.get("state_add") or op["state_set"]
                current = self._state(unit, key)
                value = (current if op.get("state_add") else 0) + op.get("value", 1)
                if op.get("cap") is not None:
                    value = min(value, op["cap"])
                duration = op.get("duration_sec")
                if duration is not None:
                    expires = _time(self.t, duration)
                else:
                    expires = self.states[unit][key][1] if op.get("state_add") and current else inf
                self.states[unit][key] = max(0, value), expires
                if op.get("state_set") == "shield":
                    self._event("on_shield", ctx, target=unit)

    def _gain(self, element, amount, ctx, *, emit_apply=True):
        was = self.marks[element]
        count = min(amount, MARK_CAP - was)
        self.marks[element] += count
        self.last_mark = element
        self.mark_history[element.name.lower()] = self.t
        if element == Element.LIGHT and not was:
            self.light_ready = _time(self.t, 5)
        self.log.append(f"{element.name.lower()}印记 +{count}")
        context = replace(ctx, element=element, count=count)
        if count:
            self._event("on_gain_mark", context)
        if emit_apply:
            self._event("on_apply_mark", context)

    def _mark_add(self, hit, ctx):
        copied = self.last_mark
        for element, count in hit.get("mark_add", {}).items():
            self._gain(Element(int(element)), count, ctx)
        if copied and (count := hit.get("copy_last_mark")):
            if hit.get("copy_last_mark_fallback") and self.marks[copied] == MARK_CAP:
                available = [element for element in ELEMENTS if self.marks[element] < MARK_CAP]
                if not available:
                    return
                self.used_mark_rng = True
                copied = self.mark_random.choice(available)
            self._gain(copied, count, ctx)

    def _record(self, ctx, breakdown):
        if ctx.unit[1] and not self.config.include_kibo_damage:
            return 0
        damage = breakdown.damage
        track = "kibo" if ctx.unit[1] else breakdown.track
        key = f"{track}_dmg"
        setattr(self.settlement, key, getattr(self.settlement, key) + damage)
        self.settlement.breakdown.append(breakdown)
        self.settlement.step_total_dmg += damage
        self.total += damage
        if damage:
            self.last_damage_time = self.t
        self.attribution[ctx.unit] += damage
        if self.enemy.is_broken:
            self.break_damage += damage
        return damage

    def _tags(self, ctx, hit):
        action = action_category(ctx.action)
        element = ctx.element.name.lower()
        tags = hit.get("tags", ())
        # A follow-up can use a different damage type from the command which launched it.
        if not ctx.unit[1]:
            action = next((tag for tag in tags if tag in ("a", "z", "e", "r", "f", "intro")), action)
        return tuple(dict.fromkeys((action, element, *(tag for tag in tags if tag not in ELEM_TAG_MAP))))

    def _skill_mult(self, unit, ref):
        actor = self.actors[unit]
        skill_id = ref["skill_id"]
        book = self.registry["kibos" if unit[1] else "heroes"]["skills"][str(skill_id)]
        levels = book["levels"]
        # 子技能的元素参数随母技能成长，直接指定的技能等级优先。
        level = actor.skills.get(skill_id, actor.skills.get(book.get("parent_skill"), 1))
        level = min(level, max(map(int, levels)))
        data = levels[str(level)]
        if element := ref.get("element_id"):
            value = next(p["values"]["1"] for p in data["parameters"] if p["element_id"] == element)
            return bp_to_f32(value)
        text = data["display_multipliers"][ref.get("display_index", 0)]
        share = ref.get("level_shares", {}).get(str(level), ref.get("share", 1))
        return f32_mul(f32_div(text.removesuffix("%"), 100), share)

    def _hit_branch(self, hit, ctx):
        return next((branch for branch in hit.get("branches", ())
                     if self._conditions(branch.get("condition"), ctx, ctx.unit)), {})

    def _mult(self, hit, ctx, branch=None):
        if branch is None:
            branch = self._hit_branch(hit, ctx)
        chosen = branch if branch.get("skill_ref") is not None or branch.get("mult") is not None else hit
        if chosen.get("skill_ref") is not None:
            mult = self._skill_mult(ctx.unit, chosen["skill_ref"])
        elif role := chosen.get("skill_role"):
            mult = self._skill_mult(ctx.unit, {**role, "skill_id": self.actors[ctx.unit].skill_system[role["slot"]]})
        else:
            mult = f32(chosen["mult"])
        grade_mult = _grade_value(hit.get("grade_multipliers", {}), self.actors[ctx.unit].grade)
        return f32_mul(mult, grade_mult) if grade_mult is not None else mult

    def _crit_options(self, roll):
        return dict(crit_mode=self.config.crit_mode, rng_int=roll if self.config.crit_mode == "random" else None,
                    cancel_level_pressure=self.config.enemy.cancel_level_pressure)

    def _reaction_damage(self, fn, ctx, count, tags, *args):
        roll = self.random.randrange(10000)
        if not self.damage:
            return 0
        attacker = self._combatant(ctx.unit, ctx, tags)
        defender = self._defender(ctx, tags).as_combatant()
        return self._record(ctx, fn(attacker, defender, count, *args, registry=self.registry,
                                    **self._crit_options(roll)))

    def _miaomiao_followups(self, ctx, attacker):
        source = self._miaomiao_source(ctx.unit)
        if source is None:
            return
        rules = self.miaomiao_rules.get(source, {})
        bonus = rules.get("miaomiao_true_damage_bonus")
        credit = replace(ctx, unit=source)
        defender = self._defender(ctx, ()).as_combatant()
        ratio = f32_mul(0.02, f32_add(1, bonus[0].value)) if bonus else 0.02
        damage = self._settle_miaomiao(credit, attacker, defender, ratio, MIAOMIAO_COMBO)
        self.parallel.append(ParallelEventRecord(
            t=self.t if self.timed else None, source=self.actors[source].name, type="hero_followup",
            slot=source[0], action=MIAOMIAO_COMBO, dmg=damage,
        ))
        if extra := rules.get("miaomiao_extra_true_hit_atk_ratio"):
            spec, trigger = extra
            if self.t < self.trigger_ready[trigger.id]:
                return
            condition = trigger.condition
            self.trigger_ready[trigger.id] = _time(self.t, condition["cooldown_sec"]) if self.timed else inf
            followup = _Context(source, MIAOMIAO_GRADE_2)
            frames = condition["hit_frames"]
            hit = {"mult": f32_div(spec.value, len(frames))}
            for frame in frames:
                offset = frame / condition["frames_per_sec"] if self.timed else 0
                self._enqueue(_time(self.t, offset), followup, hit=hit, kind="hero_followup", detached=True)

    def _settle_miaomiao(self, ctx, attacker, defender, ratio, action):
        spec = DamageSpec(track="true", skill_mult=ratio, tags=(action,))
        return self._record(ctx, settlement.settle_damage(attacker, defender, spec, self.registry))

    def _apply_dot(self, effect, ctx, event_kind, mult, poise=0, track="normal"):
        rule = DOTS[effect]
        ctx = replace(ctx, element=rule.element)
        tags = self._tags(ctx, {"tags": ("dot", effect)})
        attacker = self._combatant(ctx.unit, ctx, tags)
        if effect == "poison" and track == "normal":
            # Full defense penetration retains elemental, general and level modifiers.
            stats = attacker.stats.model_copy(update={"def_pen_pct": f32(1)})
            attacker = attacker.model_copy(update={"stats": stats})
        self.ailments.apply(self.t, effect, ctx, event_kind, attacker, mult, poise, track)
        self.log.append(f"{self.actors[ctx.unit].name} 施加{rule.name}")

    def _periodic_damage(self):
        for layer, mult, terminal in self.ailments.pulses(self.t):
            ctx = layer.context
            tags = ("dot", layer.effect, "terminal") if terminal else ("dot", layer.effect)
            hit = {"tags": tags, "mult": mult, "poise_mult": layer.poise, "track": layer.track}
            damage = self._hit(hit, ctx, snapshot=layer.attacker)
            self.parallel.append(ParallelEventRecord(
                t=self.t, source=self.actors[ctx.unit].name, type=layer.event_kind,
                slot=ctx.unit[0], action=ctx.action, dmg=damage,
            ))

    def _hit(self, hit, ctx, *, snapshot=None):
        branch = self._hit_branch(hit, ctx)
        mult = self._mult(hit, ctx, branch)
        if hit.get("heal"):
            target = {"self": ctx.unit, "partner": (ctx.unit[0], not ctx.unit[1])}.get(hit.get("heal_target"), self.hero)
            healed = tuple(u for u in self.actors if not u[1]) if hit.get("heal_target") == "team_heroes" else (target,)
            self._event("on_heal", replace(ctx, hit_tags=tuple(hit.get("tags", ()))), target=target, healed=healed)
            return 0
        poise_mult = branch.get("poise_mult", hit.get("poise_mult", 0))
        if not mult and not poise_mult:
            return 0
        tags = self._tags(ctx, hit)
        track = hit.get("track", "normal")
        # Hit-triggered effects take effect after this hit. Mark auras were applied earlier.
        attacker = snapshot if snapshot is not None else self._combatant(ctx.unit, ctx, tags)
        defender = self._defender(ctx, tags)
        self.action_live.setdefault((ctx.unit, ctx.action), (attacker.stats, defender.stats))
        roll = self.random.randrange(10000)
        damage = 0
        if mult and self.damage:
            spec = DamageSpec(track=track, element=ctx.element, scaling_stat=hit.get("scaling_stat", "atk"),
                              skill_mult=mult, tags=tags, **self._crit_options(roll))
            damage = self._record(ctx, settlement.settle_damage(attacker, defender.as_combatant(), spec, self.registry))
        if poise_mult:
            poise = settlement.calc_skill_poise_damage(
                attacker, defender, poise_mult, element=ctx.element, skill_break_eff=f32_sub(attacker.stats.break_eff, 1),
                damage_track=track, cancel_level_pressure=self.config.enemy.cancel_level_pressure, registry=self.registry,
            ).poise_damage
            if poise:
                self._poise_hit(poise, ctx)
        # An intrinsic strike settles damage and poise, without starting a new hit/crit/reaction chain.
        if snapshot is not None or "kibo_followup" in tags:
            return damage
        if tags[0] != action_category(ctx.action):
            ctx = replace(ctx, action=tags[0])
        self._event("on_hit", replace(ctx, hit_tags=tags), direct=track == "normal" and bool(mult) and "dot" not in tags)
        if track == "normal" and mult:
            if self.damage and not ctx.unit[1]:
                self._miaomiao_followups(ctx, attacker)
            mode = "random" if self.config.crit_mode == "expected" else self.config.crit_mode
            rate, _, _, critical = settlement.calc_crit_mult(
                attacker.stats.cri, attacker.stats.cri_dmg, defender.stats.cri_def, defender.stats.cri_dmg_down, mode, roll,
            )
            # Expected damage still samples critical passives. Failed draws matter too.
            if self.config.crit_mode == "expected" and 0 < rate < 1 and any(
                owner in (None, ctx.unit) and self._conditions(trigger.condition, ctx, owner or self.hero)
                for owner, trigger in self.triggers["on_crit"]
            ):
                self.proc_rolls += 1
            if critical:
                self._event("on_crit", ctx, direct="dot" not in tags)
        if self.timed and self.t >= self.light_ready and self.marks[Element.LIGHT]:
            self.light_ready = _time(self.t, 5)
            light = replace(ctx, element=Element.LIGHT)
            damage += self._reaction_damage(reactions.calc_light_mark_periodic, light, self.marks[Element.LIGHT],
                                            ("normal", "light"))
            self.log.append("光印记·平和")
        return damage

    def _remove_marks(self, element, count):
        before = {(elements, minimum): self._mark_count(elements) for elements, minimum in self.mark_threshold_drops}
        self.marks[element] -= count
        for (elements, minimum), previous in before.items():
            if previous >= minimum > self._mark_count(elements):
                self.mark_threshold_drops[elements, minimum] = self.t

    def _consume(self, hit, ctx):
        total, damage = 0, 0
        for op in hit.get("mark_consume", ()):
            if not self._conditions(op.get("condition"), ctx, ctx.unit):
                continue
            remaining = op["max_count"]
            minimum = op.get("min_element_count")
            for raw in op["elements"]:
                element = Element(raw)
                if minimum is not None and self.marks[element] < minimum:
                    continue
                count = min(remaining, self.marks[element])
                if not count:
                    continue
                self._remove_marks(element, count)
                if element == Element.LIGHT and not self.marks[element]:
                    self.light_ready = inf
                remaining -= count
                total += count
                reaction = replace(ctx, element=element, count=count)
                name = element.name.lower()
                self.log.append(f"消耗 {count} 枚{name}印记")
                self._event("on_consume_mark", reaction)
                if op.get("apply_pursuit") and self.static.slots[ctx.unit[0] - 1].hero.profession_id == Profession.BREAKER:
                    self.pursuit = min(6, self.pursuit + count)
                    self.log.append(f"乘胜追击 {self.pursuit} 层")
                if op.get("trigger_overlimit", True):
                    damage += self._reaction_damage(reactions.calc_overlimit_burst, reaction, count,
                                                    ("overlimit", name), element)
                    self._event("on_overlimit", reaction)
                    damage += self._secondary(reaction)
                if not remaining or minimum is not None:
                    break
        return replace(ctx, count=total), damage

    def _freeze(self, duration):
        scale = 1
        if self.enemy.diminishing_returns:
            self.freeze_history = [t for t in self.freeze_history if not self.timed or self.t - t < 20]
            scale = max(0, 1 - 0.5 * len(self.freeze_history))
            self.freeze_history.append(self.t)
        self.freeze_until = max(self.freeze_until, _time(self.t, f32_mul(duration, scale)))

    def _secondary(self, ctx):
        element, count = ctx.element, ctx.count
        rule = reactions.OVERLIMIT_SECONDARY[element]
        name = element.name.lower()
        self.log.append(f"{name}超限")
        if element == Element.FIRE:
            if self.timed:
                for index in range(1, rule["ticks"] + 1):
                    self._enqueue(_time(self.t, index * rule["tick_interval_sec"]), ctx, kind="fire_burn", detached=True)
        elif element == Element.ICE:
            self._freeze(f32_mul(count, rule["duration_sec_per_mark"]))
        elif element == Element.LIGHT:
            return self._reaction_damage(reactions.calc_light_overlimit_true_followup, ctx, count, ())
        elif element == Element.WIND:
            if self.legality:
                self.legality.restore(self.hero, f32_mul(count, rule["per_mark"]))
            self.log.append(f"回能 {float(f32_mul(count, rule['per_mark'])):.3g}")
        else:
            target = self.hero if element == Element.THUNDER else ctx.unit
            buff = BuffSpec(id=f"overlimit:{name}:{target[0] if element == Element.THUNDER else 0}",
                            name=f"{name}超限", source="marks", target_scope=rule["target"],
                            stat_channel=rule["channel"], stage=rule["stage"],
                            value=f32_mul(count, rule["per_mark"]), duration_sec=rule["duration_sec"])
            self._apply_buff(buff, target)
        return 0

    def _poise_hit(self, amount, ctx):
        self.last_poise_hit = self.t
        applied = min(self.enemy.current_poise, amount)
        self.settlement.poise_damage += int(applied)
        self.enemy.current_poise = max(f32(0), f32_sub(self.enemy.current_poise, applied))
        if self.enemy.current_poise <= 0:
            self._break(ctx)
        elif self._poise_status() == "CRITICAL_EXECUTE":
            self.spent_combos.add("STAGE1_70PCT")

    def _break(self, ctx):
        self.enemy.current_poise = f32(0)
        self.enemy.break_count += 1
        self.enemy.is_broken = True
        self.spent_combos.update(("STAGE1_70PCT", "CRITICAL_EXECUTE"))
        self.broken_until = _time(self.t, self.enemy.break_duration_sec)
        self.break_windows.append((self.t, self.broken_until))
        self.log.append(f"敌方破韧，持续 {float(self.enemy.break_duration_sec):g}s")
        for (unit, _), (expires, buff) in self.break_buffs.items():
            if self._alive(expires):
                self._apply_buff(buff, unit)
        self.break_buffs.clear()
        self._event("on_break", ctx)

    def _poise_status(self):
        return enemy.classify_poise_status(self.enemy.current_poise, self.enemy.max_poise,
                                         is_broken=self.enemy.is_broken, stage1_ratio=self.enemy.stage1_combo_ratio,
                                         critical_ratio=self.enemy.critical_break_ratio)

    def _combo_window_kind(self):
        if not self.enemy.has_poise or self.enemy.is_broken:
            return None
        status = self._poise_status()
        if status == "CRITICAL_EXECUTE" and "CRITICAL_EXECUTE" not in self.spent_combos:
            return "CRITICAL_EXECUTE"
        if status == "STAGE1_COMBO" and "STAGE1_70PCT" not in self.spent_combos:
            return "STAGE1_70PCT"
        return None

    def _expire(self, when):
        if self.legality:
            self.legality.advance(when, self.hero, self._auto_energy_bonus)
        previous, self.t = self.t, when
        if not self.timed:
            return
        for key, active in list(self.buffs.items()):
            if not self._alive(active.until):
                self.transient.append(self._buff_view(active, "EXPIRE"))
                del self.buffs[key]
            elif active.layer_expirations:
                remaining = tuple(end for end in active.layer_expirations if self._alive(end))
                expired = active.stacks - len(remaining)
                if expired:
                    self.transient.append(self._buff_view(replace(active, stacks=expired), "EXPIRE"))
                    active.layer_expirations = remaining
                    active.stacks = len(remaining)
        if self.enemy.is_broken and when >= self.broken_until:
            self.enemy.is_broken = False
            self.pursuit = 0
            self.spent_combos.clear()
            self.enemy.max_poise = enemy.calc_dynamic_max_poise(
                self.enemy.base_max_poise, self.enemy.break_count,
                enable_dynamic_toughness=self.enemy.enable_dynamic_toughness, steps=self.enemy.dynamic_toughness_steps,
            )
            self.enemy.current_poise = self.enemy.max_poise
        if not self.enemy.is_broken and self.enemy.current_poise < self.enemy.max_poise:
            start = max(previous, _time(self.last_poise_hit, self.enemy.recovery_delay_sec))
            if when > start:
                recovered = f32_mul(f32_mul(self.enemy.max_poise, self.enemy.recovery_rate), when - start)
                self.enemy.current_poise = min(self.enemy.max_poise, f32_add(self.enemy.current_poise, recovered))
        if self.legality:
            self.legality.recharge(self.t, self._cooldown_modifier)

    def _enqueue(self, when, ctx, **values):
        self.order += 1
        heappush(self.queue, _Impact(when, self.order, ctx, **values))

    def _auto_energy_bonus(self, unit):
        return self.actors[unit].panel.other.get(227, 0)

    def _attack_energy_bonus(self, unit, ctx, hit):
        stats = self._combatant(unit, ctx, self._tags(ctx, hit)).stats
        return stats.sp_get_up + stats.other.get(228, 0)

    def _cooldown_modifier(self, unit, action):
        ctx = _Context(unit, action, self.actors[unit].elements[0])
        stats = self._combatant(unit, ctx, self._tags(ctx, {})).stats
        # The panel field stores a positive reduction for hero E and existing custom Kibo bonuses.
        reduction = stats.skill_cd_down if unit[1] or action == "e" else 0
        return f32_sub(stats.other.get(CD_SKILL, 0), reduction)

    def _check_cast(self, unit, action, bp, *, extra_cd_until=0):
        if not self.legality:
            return True
        self.legality.recharge(self.t, self._cooldown_modifier)
        return self.legality.cast(unit, action, bp.get("skill_id"), self.t,
                                  self._cooldown_modifier(unit, action),
                                  extra_cd_until=extra_cd_until)

    def _cast(self, name, unit, bp, duration, *, kind="", starlink=None, on_hit=None):
        actor = self.actors[unit]
        if self.legality and bp.get("energy_incomplete"):
            self.legality.warn("incomplete_energy_data", unit, name, "该动作的逐段回能尚未完全核实")
        category = action_category(name)
        ctx = _Context(unit, name, actor.elements[0], starlink=starlink)
        ops = bp.get("buff_ops", ())
        self._action_ops(ops, "cast", ctx)
        self._event("on_cast", ctx)
        self.last_cast[unit, category] = self.t
        self._queue_action(ctx, bp, duration, kind=kind, on_hit=on_hit)

    def _summon_hits(self, unit, source):
        # The summoning action and the source of the summon damage can differ.
        # Replay only the detached subtrack, without another cast or cooldown.
        blueprint = self._actor_blueprint(unit, source)
        hits = [h for h in (blueprint or {}).get("hits", ()) if h.get("summon_tick")]
        if not hits:
            raise ValueError(f"召唤物动作 {source} 缺少攻击段")
        cast_id = self.order
        for hit in hits:
            if not self.timed and hit["t"] > blueprint["full_duration"]:
                continue
            element = hit.get("element")
            ctx = _Context(unit, source, self.actors[unit].elements[0] if element is None else Element(element))
            delay = hit["t"] - hit["launch_t"] if self.timed else 0
            self._enqueue(_time(self.t, delay), ctx, hit=hit, detached=True,
                          kind="detached_hit", cast_id=cast_id)

    def _queue_action(self, ctx, bp, duration, *, kind, on_hit=None):
        unit = ctx.unit
        ops = bp.get("buff_ops", ())
        group = bp.get("replace_pending")
        if group:
            self.queue[:] = [item for item in self.queue if not (item.group == group and item.context.unit == unit)]
            heapify(self.queue)
        hits = [(i, hit) for i, hit in enumerate(bp.get("hits", ())) if
                not hit.get("summon_tick") and (hit.get("launch_t") or 0) <= duration
                and (hit.get("detached") or hit["t"] <= duration)]
        if not self.timed and not unit[1]:
            hits = [(i, hit) for i, hit in hits if hit["t"] <= bp["full_duration"]]
        hits.sort(key=lambda item: item[1]["t"])
        # The expanded blueprint is the single-cast projection for inspection and step
        # mode. On the battle clock each application joins the shared target stack once.
        if self.timed and (schedule := bp.get("periodic_damage")):
            tick = next(hit for _, hit in hits if "dot" in hit.get("tags", ()))
            if schedule["effect"] == "fog_poison":
                # Only the step-mode projection has the layer count baked into the ratio.
                tick = {**tick, "skill_ref": {**tick["skill_ref"], "share": 1.0}}
            hits = [(i, hit) for i, hit in hits if "dot" not in hit.get("tags", ())]
            for start in schedule["applications"]:
                self._enqueue(_time(self.t, start), ctx, application=(schedule["effect"], tick),
                              kind=kind, group=group, detached=True)
        last_ops = tuple(op for op in ops if op["at"] == "hit_last")
        cast_id = self.order if on_hit or self.legality else None
        for index, (source_index, hit) in enumerate(hits):
            detached = hit.get("detached", False)
            element = hit.get("element")
            offset = hit["t"] if self.timed else 0 if unit[1] else min(hit["t"], duration)
            self._enqueue(_time(self.t, offset), replace(ctx, element=ctx.element if element is None else Element(element)),
                          hit=hit, ops=last_ops if index == len(hits) - 1 else (),
                          kind=kind or ("detached_hit" if detached else ""), detached=detached, group=group,
                          cast_id=cast_id, followup=on_hit["action"]
                          if on_hit and on_hit["hit_index"] == source_index else None)
        end_ops = tuple(op for op in ops if op["at"] == "end")
        if end_ops:
            self._enqueue(_time(self.t, duration), ctx, ops=end_ops, detached=not unit[1], cast_id=cast_id)
        if self.legality:
            for event in bp.get("energy_events", ()):
                if (event.get("launch_t") or 0) <= duration and (event.get("detached") or event["t"] <= duration):
                    self._enqueue(_time(self.t, event["t"]), ctx, energy=event,
                                  detached=event.get("detached", False), group=group, kind=kind, cast_id=cast_id)

    def _settle_impacts(self, *, boundary_main=False):
        events = []
        delayed = []
        replaced_casts = set()
        while self.queue and self.queue[0].t == self.t:
            event = heappop(self.queue)
            if event.cast_id in replaced_casts:
                continue
            if boundary_main and event.kind:
                delayed.append(event)
            elif event.hit is None or self._conditions(event.hit.get("condition"), event.context, event.context.unit):
                events.append(event)
                if event.followup:
                    replaced_casts.add(event.cast_id)
        if replaced_casts:
            self.queue[:] = [item for item in self.queue if item.cast_id not in replaced_casts]
            heapify(self.queue)
        for event in delayed:
            heappush(self.queue, event)
        for event in events:
            if event.hit is not None:
                self._mark_add(event.hit, event.context)
        impacts, energy_events, hit_casts = [], [], set()
        for event in events:
            if event.application:
                effect, tick = event.application
                self._apply_dot(effect, event.context, event.kind, self._mult(tick, event.context),
                                tick["poise_mult"], tick["track"])
                continue
            if event.energy is not None:
                energy_events.append(event)
                continue
            if event.kind == "fire_burn":
                damage = self._reaction_damage(reactions.calc_fire_overlimit_burn_tick, event.context, event.context.count,
                                               ("dot", "fire"))
            elif event.context.action == MIAOMIAO_GRADE_2:
                ctx = event.context
                attacker = self._combatant(ctx.unit, ctx, ())
                defender = self._defender(ctx, ()).as_combatant()
                damage = self._settle_miaomiao(ctx, attacker, defender, event.hit["mult"], MIAOMIAO_GRADE_2)
            elif event.hit is not None:
                self._action_ops(event.hit.get("buff_ops", ()), "hit_start", event.context)
                if self.legality and (energy := event.hit.get("energy")):
                    ctx = event.context
                    self.legality.hit(ctx.unit, event.cast_id, energy, self.t, self.hero,
                                      lambda unit: self._attack_energy_bonus(unit, ctx, event.hit))
                damage = self._hit(event.hit, event.context)
                if not event.hit.get("heal"):
                    hit_casts.add(event.cast_id)
            else:
                damage = 0
            impacts.append((event, damage))
        for event in energy_events:
            ctx = event.context
            if ((not event.energy.get("on_hit") or event.cast_id in hit_casts)
                    and self._conditions(event.energy.get("condition"), ctx, ctx.unit)):
                self.legality.explicit_recovery(ctx.unit, event.energy)
        for event, damage in impacts:
            ctx = event.context
            if event.hit is not None:
                ctx, secondary = self._consume(event.hit, ctx)
                damage += secondary
                for at in ("cast", "hit_last", "end"):
                    self._action_ops(event.hit.get("buff_ops", ()), at, ctx)
                self._action_ops(event.ops, "hit_last", ctx)
                if event.followup:
                    duration = event.followup.get("anim_duration") or event.followup["full_duration"]
                    self.actors[ctx.unit].busy_until = max(
                        self.actors[ctx.unit].busy_until, _time(self.t, duration),
                    )
                    self._queue_action(ctx, event.followup, duration, kind=event.kind)
            else:
                self._action_ops(event.ops, "end", ctx)
            if event.kind:
                self.parallel.append(ParallelEventRecord(
                    t=self.t if self.timed else None, source=self.actors[ctx.unit].name, type=event.kind,
                    slot=ctx.unit[0], action=ctx.action, dmg=damage,
                ))

    def _small(self, actor):
        return actor.actions.get("small_skills", ())

    def _kibo_variant(self, unit, bp, branches):
        variants = branches.get("variants", ())
        if not variants:
            return bp
        actor = self.actors[unit]
        skill = bp["skill_id"]
        count = actor.cast_counts.get(skill, 0) + 1
        extra = []
        for variant in variants:
            if period := variant.get("every"):
                eligible = count % period == 0
            elif states := variant.get("state_values"):
                eligible = all(self._state(unit, name) == value for name, value in states.items())
            else:
                eligible = all(
                    max((buff.stacks for _, buff in self._named_buffs(name, unit)), default=0) >= minimum
                    for name, minimum in variant["buff_stacks"].items()
                )
            if eligible:
                if variant.get("additive"):
                    extra.append(variant["action"])
                else:
                    bp = {**variant["action"], "skill_id": skill}
        if extra:
            phases = (bp, *extra)
            bp = {**bp, "full_duration": max(phase["full_duration"] for phase in phases),
                  "anim_duration": max(phase.get("anim_duration") or phase["full_duration"] for phase in phases),
                  "hits": [hit for phase in phases for hit in phase["hits"]],
                  "buff_ops": [op for phase in phases for op in phase["buff_ops"]]}
        return bp

    def _cast_kibo(self, unit, bp, name, kind):
        actor = self.actors[unit]
        skill = bp["skill_id"]
        branches = actor.actions.get("branches", {}).get(str(skill), {})
        variant_cooldown = branches.get("variant_cooldown_sec")
        original = bp
        bp = self._kibo_variant(unit, bp, branches)
        separate_cooldown = variant_cooldown is not None and bp is not original
        deadline = actor.cooldowns.get(skill, 0)
        if name == "q" and not separate_cooldown and not self._check_cast(unit, name, original, extra_cd_until=deadline):
            return
        if self.timed and variant_cooldown is not None and self.t < deadline:
            if self.legality:
                self.legality.cooldown_ready(unit, name, deadline, self.t)
            self.log.append(f"{actor.name} 特技冷却中")
            return
        if branches.get("variants"):
            actor.cast_counts[skill] = actor.cast_counts.get(skill, 0) + 1
        duration = bp.get("anim_duration") or bp["full_duration"]
        auto_skill = kind == "kibo_auto_hit"
        if auto_skill:
            skill_row = self.registry["kibos"]["skills"][str(skill)]
            cooldown = cooldown_duration(skill_row["cool_down_sec"], self._cooldown_modifier(unit, name))
        self._cast(name, unit, bp, duration, kind=kind, on_hit=branches.get("on_hit"))
        actor.busy_until = max(actor.busy_until, _time(self.t, duration))
        if self.timed and separate_cooldown:
            actor.cooldowns[skill] = _time(self.t, variant_cooldown)
        if auto_skill:
            actor.cooldowns[skill] = _time(self.t, cooldown)
            if self.legality:
                self.legality.auto_cast(unit, skill, self.t)
            self.log.append(f"{actor.name} 小技能 {skill_row['name']}")

    def _next_auto(self):
        actor = self.actors.get(self.kibo)
        if not actor or not self.timed or self.config.kibo_auto_skill_mode != "AUTO_CD":
            return inf, None, None
        ready = [(max(self.t, actor.cooldowns.get(bp["skill_id"], 0),
                      self.legality.auto_ready_at(self.kibo, bp["skill_id"]) if self.legality else 0,
                      _time(actor.busy_until, self.config.ai_gap_sec)), index, bp)
                 for index, bp in enumerate(self._small(actor))]
        if not ready:
            return inf, None, None
        when, index, bp = min(ready)
        return when, f"qs{index + 1}", bp

    def _run_intervals(self):
        if not self.timed:
            return
        for key, (due, interval, owner, trigger) in self.intervals.items():
            if due == self.t:
                self.intervals[key] = _time(due, interval), interval, owner, trigger
                self._trigger(trigger, owner or self.hero, _Context(owner or self.hero, "interval"))

    def _advance(self, end, *, include_boundary=False, tail_only=False, stop_new_casts=False):
        while True:
            hit_time = self.queue[0].t if self.queue else inf
            auto_time, auto_name, auto_bp = (inf, None, None) if tail_only else self._next_auto()
            if stop_new_casts and auto_time >= end:
                auto_time = inf
            interval_time = (min((item[0] for item in self.intervals.values()), default=inf)
                             if self.timed and not tail_only else inf)
            charge_time = self.legality.next_charge_at() if self.legality else inf
            dot_time = self.ailments.next_time() if self.timed else inf
            when = min(hit_time, auto_time, interval_time, charge_time, dot_time)
            if when > end or when == end and not include_boundary:
                break
            self._expire(when)
            if interval_time == when:
                self._run_intervals()
            if dot_time == when:
                self._periodic_damage()
            if auto_time == when:
                self._cast_kibo(self.kibo, auto_bp, auto_name, "kibo_auto_hit")
            self._settle_impacts()
        self._expire(end)

    def finish_damage(self):
        while self.queue or (self.timed and self.ailments.layers):
            end = self.queue[0].t if self.queue else self.ailments.next_time()
            self._advance(end, include_boundary=True, tail_only=True)

    def _transition(self, unit, previous, following):
        if following is None:
            return {}
        actor = self.actors[unit]
        predecessors = (None, previous, action_category(previous)) if previous is not None else (None,)
        return next((item for item in actor.actions.get("transitions", ())
                     if item.get("prev") in predecessors and item["next"] == following
                     and actor.grade >= item.get("hero_grade_min", 0)
                     and (not item.get("require_state")
                          or self._state(unit, item["require_state"], item.get("check_after", 0)))), {})

    def _resolve_following(self, commands, index, bp_full):
        skip_combo = not self.enemy.has_poise or (
            self.enemy.is_broken and (not self.timed or self.broken_until > _time(self.t, bp_full))
        )
        for command in commands[index:]:
            if command.token.kind == "kibo":
                continue
            if skip_combo and command.name == "f":
                continue
            return command.category if command.token.kind in ("swap", "wait") else command.name
        return None

    def _swap(self, token, commands, index):
        outgoing, start = self.hero, self.t
        self._event("on_exit", _Context(outgoing, "outro", starlink="lingering"))
        # Lingering starlink effects reach the team after the incoming hero takes the field.
        self.slot = token.target_slot
        source = self._miaomiao_source(outgoing)
        if "miaomiao_duration_sec" in self.miaomiao_rules.get(source, {}):
            self.states[self.hero][MIAOMIAO_COMBO] = self.states[outgoing].pop(MIAOMIAO_COMBO)
            self.miaomiao_sources[self.hero] = self.miaomiao_sources.pop(outgoing)
        if outro := self._actor_blueprint(outgoing, "outro"):
            self._cast("outro", outgoing, outro, outro["full_duration"], starlink="lingering")
        self.queue[:] = [item for item in self.queue if item.context.unit != (outgoing[0], True) or item.detached]
        heapify(self.queue)
        self.combo = 0
        self.previous = None
        end_swap = _time(start, self.common["swap_duration"])
        self._advance(end_swap)
        self._event("on_enter", _Context(self.hero, "intro", starlink="entry"))
        if token.cancel_intro:
            return _time(end_swap, self.common["cancel_intro_duration"]), "swap.cancel_intro"
        intro = self._actor_blueprint(self.hero, "intro")
        following = self._resolve_following(commands, index, intro["full_duration"])
        transition = self._transition(self.hero, "intro", following)
        duration, reason = action_duration(intro, "intro", following, transition, False)
        self._cast("intro", self.hero, intro, duration, starlink="entry")
        self.previous = "intro"
        return _time(end_swap, duration), reason

    def _kibo_skill(self, unit):
        actor = self.actors.get(unit)
        if not actor:
            if self.legality:
                self.legality.warn("unavailable", unit, "q", "当前角色未配置伴战奇波")
            return
        if bp := actor.actions.get("q"):
            self._cast_kibo(unit, bp, "q", "kibo_hit")
        else:
            if self.legality:
                self.legality.warn("missing_skill_data", unit, "q", "缺少奇波主动技的动作数据")
                return
            self._event("on_cast", _Context(unit, "q", actor.elements[0]))

    def _actor_action(self, command, commands, index, *, settle_tail=True):
        name = command.name
        category = action_category(name)
        unit = self.hero
        transition = self._transition(unit, self.previous, name)
        name = transition.get("override_action") or name
        if name == "a":
            name = f"a{self.combo % self._combo_length(unit) + 1}"
        bp = self._actor_blueprint(unit, name)
        if bp is None and re.fullmatch(r"a[1-6]", name):
            name = f"a{(int(name[1]) - 1) % self._combo_length(unit) + 1}"
            bp = self._actor_blueprint(unit, name)
        if bp is None:
            raise ValueError(f"{self.actors[unit].name}缺少动作 {name}")
        combo_kind = None
        if name == "f":
            combo_kind = self._combo_window_kind()
            if combo_kind is None:
                if not self.enemy.has_poise:
                    reason, message = "f.skipped_no_poise", "合击未触发：敌方无架势条，不计入计算"
                elif self.enemy.is_broken or self._poise_status() == "BROKEN":
                    reason, message = "f.skipped_broken", "合击未触发：敌方架势条已消失（破韧态），不计入计算"
                elif self._poise_status() == "NORMAL":
                    reason, message = "f.skipped_normal", "合击未触发：敌方架势未达合击阈值，不计入计算"
                else:
                    reason, message = "f.skipped_spent", "合击未触发：本管架势一阶段合击已消耗或被覆盖，不计入计算"
                self.skipped_combos.append(SkippedCombo(
                    step_index=index, original_step=command.token.step, reason=reason, message=message,
                ))
                self.log.append(message)
                if self.legality and self.legality.round is not None:
                    self.legality.warn("combo", unit, "f", message)
                return name, self.t, reason
        legal = category not in ("e", "r") or bp.get("skill_recast") or self._check_cast(unit, category, bp)
        ctx = _Context(unit, name, self.actors[unit].elements[0])
        following = self._resolve_following(commands, index, bp["full_duration"])
        after = self._transition(unit, name, following)
        duration, reason = action_duration(bp, name, after.get("override_action") or following, after,
                                          command.repeated, transition.get("next_duration_override"), cancel=name != "f")
        if not legal:
            return name, _time(self.t, duration), reason
        if len(name) == 2 and name[0] == "a" and name[1].isdigit():
            self.combo = int(name[1])
        elif category in ("z", "e", "r", "f") and not bp.get("preserve_combo"):
            self.combo = 0
        repetitions = 1 if command.repeated else bp.get("default_repeat_count", 1)
        if repetitions > 1:
            reason = f"{name}.repeat_unit_duration"
            unit_duration = bp.get("repeat_unit_duration") or duration
            for _ in range(repetitions - 1):
                self._cast(name, unit, bp, unit_duration)
                self._advance(_time(self.t, unit_duration), include_boundary=True)
            duration = unit_duration
        previous_order = self.order
        self._cast(name, unit, bp, duration)
        end = _time(self.t, duration)
        if self.timed and settle_tail and index == len(commands) and bp.get("settle_detached_tail"):
            tail_end = max((event.t for event in self.queue
                            if event.order > previous_order and event.detached and event.hit is not None), default=end)
            if tail_end > end:
                end, reason = tail_end, f"{reason}.detached_tail"
        if name == "f":
            self.executed_combos[index] = (self.enemy.break_count, combo_kind)
            if combo_kind == "CRITICAL_EXECUTE":
                self._poise_hit(self.enemy.current_poise, ctx)
            else:
                self.spent_combos.add("STAGE1_70PCT")
            if self.kibo in self.actors and (kibo_combo := self.actors[self.kibo].actions.get("break_skill")):
                self._cast_kibo(self.kibo, kibo_combo, "f", "kibo_combo_hit")
        self.previous = name
        return name, end, reason

    def _poise_view(self):
        enemy = self.enemy
        return PoiseView(current=enemy.current_poise, max=enemy.max_poise,
                         pct=100 * float(f32_div(enemy.current_poise, enemy.max_poise)) if enemy.max_poise else 0,
                         status=self._poise_status(), break_count=enemy.break_count,
                         break_rem_sec=max(0.0, self.broken_until - self.t)
                         if self.timed and enemy.is_broken else None)

    def _marks_view(self):
        return {element.name.lower(): count for element, count in self.marks.items()}

    def _carried(self, unit):
        ctx = _Context(unit, self.previous or "idle", self.actors[unit].elements[0])
        persistent = [_Buff(spec, (unit,), 1, inf, unit) for spec in self._persistent(unit, ctx, active_hero=unit)]
        active = [item for item in self.buffs.values()
                  if self._is_buff_target(item, unit, active_hero=unit) and self._alive(item.until)]
        return [self._buff_view(item, "CARRIED") for item in (*persistent, *active)]

    def _snapshot(self, step, command, annotated):
        actor = self.actors[self.hero]
        slot = self.static.slots[self.slot - 1]
        ctx = _Context(self.hero, annotated.action, actor.elements[0])
        tags = self._tags(ctx, {})
        actual = self.action_live.get((self.hero, annotated.action))
        if command.token.kind == "swap":
            actual = self.action_live.get((self.hero, "intro"))
        stats = actual[0] if actual else self._combatant(self.hero, ctx, tags).stats
        hero = HeroStepView(name=actor.name, stage1_base=slot.stage1, stage2_panel=actor.panel, stage3_live=stats,
                            carried_buffs=annotated.carried_buffs, triggered_buffs=annotated.triggered_buffs,
                            states={key: value for key in self.states[self.hero]
                                    if (value := self._state(self.hero, key))})
        kibo_view = None
        if kibo := self.actors.get(self.kibo):
            kibo_action = "q" if command.token.kind == "kibo" else annotated.action
            kibo_ctx = _Context(self.kibo, kibo_action, kibo.elements[0])
            kibo_stats = next((panels[0] for (unit, _), panels in self.action_live.items() if unit == self.kibo), None)
            cds = {}
            for bp in self._small(kibo):
                sid = bp["skill_id"]
                name = self.registry["kibos"]["skills"][str(sid)]["name"]
                cds[name] = max(0.0, kibo.cooldowns.get(sid, 0) - self.t)
            kibo_view = KiboStepView(
                active_kibo=kibo.name, stage3_live=kibo_stats or self._combatant(
                    self.kibo, kibo_ctx, self._tags(kibo_ctx, {}),
                ).stats,
                active_factors_and_skills=[self.registry["kibos"]["factors"][str(factor["dna_id"])]["name"]
                                           for factor in slot.kibo.factors.values()] + list(cds),
                auto_skill_mode=self.config.kibo_auto_skill_mode, auto_skill_cds=cds,
                pending_parallel_hits=sum(item.context.unit == self.kibo and item.hit is not None for item in self.queue),
                passive_stacks={item.spec.name: item.stacks for item in self.buffs.values() if item.owner == self.kibo},
            )
        defender = self._defender(ctx, tags).as_combatant()
        target_stats = actual[1] if actual else defender.stats
        effective_def = settlement.calc_effective_def(target_stats.def_, stats.def_pen_flat, stats.def_pen_pct)
        enemy = EnemyStepView(
            name=self.enemy.name, hp_damage_taken_total=self.total, poise=annotated.enemy_poise_after,
            effective_def=effective_def, pursuit_stacks=self.pursuit,
            active_debuffs=[self._buff_view(item, "CARRIED") for item in self.buffs.values() if ENEMY in item.targets]
            + list(self.ailments.views(self.t, self.timed)),
            freeze_remaining_sec=max(0.0, self.freeze_until - self.t) if self.timed else None,
            pending_burn_ticks=sum(item.kind == "fire_burn" for item in self.queue),
        )
        return StepSnapshot(
            step_index=step, original_step=command.token.step, time_range=annotated.time_range,
            duration_reason=annotated.duration_reason, active_slot=self.slot, action=annotated.action,
            combo_step_after=self.combo, parallel_events_settled=self.parallel, events_log=self.log,
            active_hero_state=hero, kibo_state=kibo_view, enemy_state=enemy,
            team_marks_after=annotated.team_marks_after, step_settlement=self.settlement,
        )

    def run(self, commands, *, before_step=None, collect=True, stop_new_casts=False):
        rows, snapshots, eligible = [], [], []
        for index, command in enumerate(commands, 1):
            if before_step is not None and not before_step(index, command):
                break
            token, name = command.token, command.name
            is_last = index == len(commands)
            if self.legality:
                self.legality.command = command
            start = self.t
            target = (token.target_slot, False) if token.kind == "swap" else self.hero
            carried = self._carried(target)
            self.transient, self.log, self.parallel, self.settlement = [], [], [], StepSettlement()
            self.action_live.clear()
            # The previous step used a half-open window. Apply charges due exactly at
            # this boundary before resolving a manually selected skill variant.
            self._run_intervals()
            if self.first_battle_step:
                ctx = _Context(self.hero, "intro", starlink="entry")
                self._event("combat_start", ctx)
                self._event("on_enter", ctx)
                self.first_battle_step = False
            if token.kind == "swap":
                if self.legality and token.target_slot == self.slot:
                    self.legality.warn("swap", self.hero, name, f"已在 {self.slot} 号位，无法重复切人")
                    end, reason = start, "swap.same_slot"
                else:
                    if self.legality:
                        following = next((item.name for item in commands[index:] if item.name != "q"), None)
                        token = token.model_copy(update={"cancel_intro": token.text.endswith("!") or following == "r"})
                    end, reason = self._swap(token, commands, index)
            elif token.kind == "kibo":
                self._kibo_skill(self.kibo)
                end, reason = _time(start, self.common["q_main_duration"]), "q_fixed_0.01"
            elif token.kind == "wait":
                end, reason = _time(start, token.seconds) if self.timed else start, "wait"
                self.previous = None
                self.combo = 0
            else:
                name, end, reason = self._actor_action(command, commands, index,
                                                       settle_tail=not (stop_new_casts and is_last))
            self._advance(end, include_boundary=is_last, stop_new_casts=stop_new_casts and is_last)
            if index != len(commands):
                self._settle_impacts(boundary_main=True)
            if not collect:
                continue
            annotated = AnnotatedStep(
                step=index, original_step=token.step, time_range=(start, end) if self.timed else None,
                actor=f"{self.slot}:{self.actors[self.hero].name}", action=name, duration_reason=reason,
                carried_buffs=carried, triggered_buffs=self.transient, enemy_poise_after=self._poise_view(),
                team_marks_after=self._marks_view(), parallel_events_settled=self.parallel, events_log=self.log,
            )
            rows.append(annotated)
            eligible.append(set(self.spent_combos))
            if self.damage:
                snapshots.append(self._snapshot(index, command, annotated))
        return rows, snapshots, eligible

    def summary(self, snapshots):
        duration = self.t if self.timed else None
        tracks = {key: sum(getattr(step.step_settlement, key) for step in snapshots)
                  for key in ("normal_dmg", "overlimit_dmg", "true_dmg", "kibo_dmg")}
        shares = [UnitDamageShare(slot=unit[0], kind="kibo" if unit[1] else "hero", name=actor.name,
                                  damage=self.attribution[unit], ratio=self.attribution[unit] / self.total if self.total else 0)
                  for unit, actor in self.actors.items()]
        breaks = BreakSummary(
            first_break_sec=self.break_windows[0][0] if self.timed and self.break_windows else None,
            break_count=self.enemy.break_count, combo_insertions=sorted(self.executed_combos),
            break_damage=self.break_damage, break_damage_ratio=self.break_damage / self.total if self.total else 0,
            windows=self.break_windows if self.timed else [], skipped_combos=self.skipped_combos,
        )
        return RotationSummary(total_damage=self.total, duration_sec=duration,
                               dps=self.total / duration if duration else None, break_summary=breaks,
                               damage_shares=shares, enemy_poise_profile=enemy.poise_profile(self.enemy), **tracks)
