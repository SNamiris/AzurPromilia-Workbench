"""Track the resources used by a timed legality replay."""

from dataclasses import dataclass
from math import floor, inf

from ...domain.rotation import LegalityWarning
from ...precision import bp_to_f32, f32_add, f32_mul

ENERGY_CAP = 100
FRONT_REGEN = 0.0417
BACK_REGEN = 0.02084
LOOP_LIMIT = 5
UNKNOWN_RESOURCE = frozenset(("missing_skill_data", "incomplete_energy_data"))


def remaining(deadline, now):
    return max(0.0, round(deadline - now, 9))


def cooldown_duration(base_sec, modifier):
    # Strip float32 accumulation noise before setting a deadline on the decimal timeline.
    return max(0.0, base_sec * (1 + round(float(modifier), 7)))


@dataclass
class Recharge:
    missing: int
    ready_at: float
    base_sec: float


class LegalityCheck:
    def __init__(self, actors, registry):
        self.actors = actors
        self.books = {False: registry["heroes"]["skills"], True: registry["kibos"]["skills"]}
        self.energy = dict.fromkeys(actors, float(ENERGY_CAP))
        self.recharging = {}
        self.groups = {}
        self.recover_ready = {}
        self.warnings = []
        self.noted_missing = set()
        self.tick = 0
        self.command = None
        self.round = None

    def warn(self, code, unit, action, message, **details):
        if code == "incomplete_energy_data":
            key = self.command.token.step, unit, action
            if key in self.noted_missing:
                return
            self.noted_missing.add(key)
        self.warnings.append(LegalityWarning(
            code=code, original_step=self.command.token.step, round=self.round,
            action=action, actor=self.actors.get(unit, self.actors[unit[0], False]).name,
            message=message, **details,
        ))

    def restore(self, unit, amount, *, ratio=False):
        if unit in self.energy:
            gain = f32_mul(amount, ENERGY_CAP) if ratio else amount
            self.energy[unit] = min(float(ENERGY_CAP), max(0.0, f32_add(self.energy[unit], gain)))

    def advance(self, now, front, auto_bonus):
        seconds = floor(now)
        tick = seconds * 10 + floor((now - seconds) * 10 + 1e-8)
        count = tick - self.tick
        if count <= 0:
            return
        self.tick = tick
        self.recover_ready = {key: deadline for key, deadline in self.recover_ready.items() if deadline > now}
        for unit in self.actors:
            if unit[1] or self.energy[unit] >= ENERGY_CAP:
                continue
            base = FRONT_REGEN if unit == front else BACK_REGEN
            gain = f32_mul(base, 1 + auto_bonus(unit))
            if gain <= 0:
                continue
            for _ in range(count):
                self.restore(unit, gain)
                if self.energy[unit] >= ENERGY_CAP:
                    break

    def cast(self, unit, action, skill, now, cd_modifier, *, extra_cd_until=0):
        row = self.books[unit[1]].get(str(skill))
        if row is None or not {"sp_cost", "cool_down_sec"} <= row.keys():
            self.warn("missing_skill_data", unit, action, "缺少实际施放技能的冷却或能量数据")
            return False
        key = unit, action
        pending = self.recharging.get(key)
        capacity = row.get("cooldown_charges", 1)
        groups = self._group_durations(unit, row)
        deadline = max(
            extra_cd_until,
            pending.ready_at if pending and pending.missing >= capacity else now,
            *(self.groups.get(group, now) for group, _ in groups),
        )
        ready = self.cooldown_ready(unit, action, deadline, now)
        energy, cost = self.energy[unit], row["sp_cost"]
        if energy < cost:
            gap = cost - energy
            missing = f"{gap:.2f}" if gap >= 0.005 else "<0.01"
            self.warn("energy", unit, action, f"能量 {energy:.2f}/{cost:g}，缺 {missing} 点",
                      energy=energy, energy_cost=cost)
        if not ready or energy < cost:
            return False
        self.restore(unit, -cost)
        base_sec = row.get("cool_down_sec", 0)
        if pending:
            pending.missing += 1
        elif base_sec > 0:
            self.recharging[key] = Recharge(1, self._deadline(now, base_sec, cd_modifier), base_sec)
        for group, seconds in groups:
            self.groups[group] = round(now + seconds, 9)
        return True

    def cooldown_ready(self, unit, action, deadline, now):
        cd = remaining(deadline, now)
        if cd:
            delay = f"{cd:.2f}" if cd >= 0.005 else "<0.01"
            self.warn("cooldown", unit, action, f"冷却还剩 {delay} 秒", remaining_cd_sec=cd)
        return not cd

    @staticmethod
    def _deadline(now, base_sec, modifier):
        return round(now + cooldown_duration(base_sec, modifier), 9)

    def next_charge_at(self):
        return min((item.ready_at for item in self.recharging.values()), default=inf)

    def recharge(self, now, cd_modifier):
        for key, charge in tuple(self.recharging.items()):
            while charge.ready_at <= now:
                charge.missing -= 1
                if not charge.missing:
                    del self.recharging[key]
                    break
                charge.ready_at = self._deadline(charge.ready_at, charge.base_sec, cd_modifier(*key))

    def auto_ready_at(self, unit, skill):
        row = self.books[unit[1]].get(str(skill), {})
        return max((self.groups.get(group, 0) for group, _ in self._group_durations(unit, row)), default=0)

    def auto_cast(self, unit, skill, now):
        row = self.books[unit[1]].get(str(skill), {})
        for group, seconds in self._group_durations(unit, row):
            self.groups[group] = round(now + seconds, 9)

    @staticmethod
    def _group_durations(unit, row):
        groups = []
        for prefix in ("self", "public"):
            group = row.get(f"{prefix}_cd_group")
            seconds = row.get(f"{prefix}_cd_ms", 0) / 1000
            if group and seconds > 0:
                groups.append(((unit, prefix, group), seconds))
        if row.get("gcd_ms", 0) > 0:
            groups.append(((unit, "gcd", 0), row["gcd_ms"] / 1000))
        return groups

    def reduce_cd(self, unit, action, seconds, now, *, reset=False):
        key = unit, action
        if pending := self.recharging.get(key):
            if reset:
                del self.recharging[key]
            else:
                pending.ready_at = max(now, round(pending.ready_at - seconds, 9))

    def hit(self, unit, cast_id, data, now, front, bonus):
        if not (data["hero_bp"] or data["kibo_bp"]):
            return
        key = unit, cast_id, data["source"]
        if self.recover_ready.get(key, now) > now:
            return
        if data["interval_ms"] > 0:
            self.recover_ready[key] = round(now + data["interval_ms"] / 1000, 9)
        hero = unit[0], False
        if data["hero_bp"]:
            amount = f32_mul(bp_to_f32(data["hero_bp"]), 1 + bonus(hero))
            self.restore(hero, amount)
            if unit == front:
                for other in self.actors:
                    if not other[1] and other != hero:
                        self.restore(other, f32_mul(amount, 0.5))
        if data["kibo_bp"]:
            for other in self.actors:
                if other[1] and (unit == front or other[0] == unit[0]):
                    self.restore(other, f32_mul(bp_to_f32(data["kibo_bp"]), 1 + bonus(other)))

    def explicit_recovery(self, unit, event):
        recipient = event["recipient"]
        target = (unit[0], False) if recipient == "owner" else unit
        amount = event["amount"]
        if recipient != "team":
            self.restore(target, amount)
        share = event.get("share", "none")
        fraction = 1 if recipient == "team" or share == "all" else 0.5 if share == "half" else 0
        if fraction:
            for ally in self.actors:
                if not ally[1] and (recipient == "team" or ally != target):
                    self.restore(ally, f32_mul(amount, fraction))

    def signature(self, now, cast_ids):
        return (
            self.energy.copy(),
            {key: (charge.missing, remaining(charge.ready_at, now), charge.base_sec)
             for key, charge in self.recharging.items()},
            {key: remaining(t, now) for key, t in self.groups.items() if t > now},
            {(unit, cast_ids[cast], source): remaining(t, now)
             for (unit, cast, source), t in self.recover_ready.items() if t > now and cast in cast_ids},
            round((self.tick + 1) / 10 - now, 9),
        )
