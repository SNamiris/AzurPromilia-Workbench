"""Expand rotation tokens into ordered commands and select action durations."""

from collections.abc import Callable
from dataclasses import dataclass

from ...domain.rotation import RotationToken
from .dsl import ACTION_RANGE, RotationValidationError, validate_rotation

ValidatorHook = Callable[[RotationToken], None]

def action_category(action):
    return action[0] if action.startswith(("a", "z")) else action

@dataclass(frozen=True)
class _Command:
    token: RotationToken
    name: str
    part: int = 0
    last_part: bool = True
    repeated: bool = False
    inserted: bool = False

    @property
    def key(self):
        return self.token.step, self.part

    @property
    def category(self):
        return {"swap": "swap", "wait": "w"}.get(self.token.kind, action_category(self.name))


def _commands(config, slot_count, validator):
    parsed = validate_rotation(config.script, config.initial_slot, slot_count)
    if parsed["errors"]:
        raise RotationValidationError(parsed["errors"])
    commands = []
    for values in parsed["tokens"]:
        token = RotationToken.model_validate(values)
        if validator is not None:
            validator(token)
        if bounds := ACTION_RANGE.fullmatch(token.text):
            names = [f"a{index}" for index in range(int(bounds[1]), int(bounds[2]) + 1)]
            repeated = False
        elif token.text[1:2] == "*" and token.text[2:]:
            names = [token.text[:2]] * int(token.text[2:].lstrip("0"))
            repeated = True
        elif token.kind == "combo":
            names, repeated = ["f"], False
        else:
            names, repeated = [token.text], False
        commands.extend(_Command(token, name, index, index == len(names) - 1, repeated)
                        for index, name in enumerate(names))
    if set(config.combo_insertions) - set(range(1, len(parsed["tokens"]) + 1)):
        raise ValueError("合击插入步位超出原始轴")
    if any(slot > slot_count for slot in config.kibo_passive_overrides):
        raise ValueError("奇波常驻覆写槽位超出编队")
    return _insert(commands, set(config.combo_insertions))


def _insert(commands, steps):
    expanded = []
    for command in commands:
        expanded.append(command)
        if command.last_part and not command.inserted and command.token.step in steps:
            expanded.append(_Command(command.token.model_copy(update={"kind": "combo"}),
                                     "f", part=-1, inserted=True))
    return expanded

def action_duration(bp, name, following, transition, repeated, override=None, *, cancel=True):
    full = bp["full_duration"]
    if override is not None:
        return override, f"{name}.transition"
    if cancel and (duration := transition.get("prev_duration_override")) is not None:
        return duration, f"{name}.transition_cancel"
    if repeated and bp.get("repeat_unit_duration") is not None:
        return bp["repeat_unit_duration"], f"{name}.repeat_unit_duration"
    if cancel and following:
        windows = bp.get("cancel_to", {})
        for target in (following, action_category(following)):
            if target in windows:
                return windows[target], f"{name}.cancel_to.{target}"
    return full, f"{name}.full"

def _expanded(commands):
    # Preserve the input actions so transitions are replayed from valid DSL tokens.
    parts = []
    for command in commands:
        name = command.name
        if command.repeated:
            name += "1"
        elif command.token.kind == "swap" and command.token.cancel_intro:
            name = f"{command.token.target_slot}!"
        parts.append(name)
    return " ".join(parts)
