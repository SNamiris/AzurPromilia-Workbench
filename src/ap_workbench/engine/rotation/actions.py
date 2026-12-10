"""Expand rotation tokens into ordered commands and select action durations."""

from collections.abc import Callable
from dataclasses import dataclass
from itertools import groupby

from ...domain.rotation import RotationToken
from .dsl import ACTION_RANGE, validate_rotation_config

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
    if config.slot_count is not None and config.slot_count != slot_count:
        raise ValueError(f"该轴为 {config.slot_count} 人轴，不能用于 {slot_count} 人编队")
    parsed = validate_rotation_config(config, slot_count)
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

def _expanded(commands, initial_slot, *, loop=None):
    # Preserve the input actions so transitions are replayed from valid DSL tokens.
    parts = []
    for step, step_commands in groupby(commands, key=lambda command: command.token.step):
        if loop and step == loop["start_step"]:
            parts.append("[")
        for command in step_commands:
            name = command.name
            if command.repeated:
                name += "1"
            elif command.token.kind == "swap" and (
                    command.token.text.endswith("!") or not loop and command.token.cancel_intro):
                name = f"{command.token.target_slot}!"
            parts.append(name)
        if loop and step == loop["end_step"]:
            parts.append("]")
    return f"@{initial_slot} " + " ".join(parts)
