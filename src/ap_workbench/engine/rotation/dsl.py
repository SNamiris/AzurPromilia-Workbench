"""Tokenize and validate the rotation DSL."""

import re
from bisect import bisect_right
from math import isfinite

from ...domain.rotation import RotationToken

LEXEME = re.compile(
    r"(?P<space>\s+)|(?P<comment>#[^\n]*)|(?P<swap>[0-9]!?)|"
    r"(?P<attack>a(?:\*[0-9]*|[0-9]+(?:-[0-9]+)?)?)|"
    r"(?P<heavy>z(?:\*[0-9]*|[0-9]+)?)|(?P<kibo_small>qs[0-9]*)|(?P<kibo>q[0-9]*)|"
    r"(?P<skill>[er])|(?P<combo>[fF])|(?P<wait>w\([^\n)]*\)|w)|(?P<unknown>[^\s#])"
)
SECONDS = re.compile(r"(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)")
ACTION_RANGE = re.compile(r"a([1-6])-([1-6])")
PARALLEL_KINDS = {"kibo", "kibo_small"}

class RotationValidationError(ValueError):
    def __init__(self, errors):
        self.errors = errors
        super().__init__("；".join(error["message"] for error in errors))

def validate_rotation(script: str, initial_slot: int = 1, slot_count: int = 3) -> dict:
    active = initial_slot
    tokens, errors = [], []
    summary = dict(step_count=0, q_count=0, combo_count=0, swap_count=0)
    newlines = [-1, *(m.start() for m in re.finditer("\n", script))]
    if not 1 <= active <= slot_count:
        errors.append({"step": 0, "line": 1, "column": 1, "text": "",
                       "message": f"初始槽位 {active} 超出编队人数 {slot_count}"})

    for match in LEXEME.finditer(script):
        kind, raw = match.lastgroup, match[0]
        if kind in ("space", "comment"):
            continue
        start, end = match.span()
        line = bisect_right(newlines, start - 1)
        token = RotationToken(step=len(tokens) + 1, line=line, column=start - newlines[line - 1],
                              start=start, end=end, text=raw, kind=kind, active_slot=active)
        error = None
        if kind == "swap":
            target = token.target_slot = int(raw[0])
            token.cancel_intro = raw.endswith("!")
            if not 1 <= target <= slot_count:
                error = f"切换槽位 {target} 超出编队人数 {slot_count}"
            elif target == active:
                error = f"已在 {active} 号位，禁止重复切人"
            else:
                summary["swap_count"] += 1
                active = token.active_slot = target
        elif kind == "kibo":
            if raw != "q":
                error = "奇波主动技仅支持 q"
            else:
                token.target_slot, token.seconds = active, 0.01
                summary["q_count"] += 1
        elif kind == "kibo_small":
            token.target_slot = active
            if raw not in ("qs1", "qs2"):
                error = "奇波小技能仅支持 qs1、qs2"
        elif kind in ("attack", "heavy"):
            argument = raw[1:]
            if argument.startswith("*"):
                count = argument[1:]
                significant = count.lstrip("0")
                if count and not significant:
                    error = "强化动作段数须为正整数"
                elif len(significant) > 4 or significant and int(significant) > 1000:
                    error = "单条强化动作最多 1000 段"
            elif kind == "attack" and argument and raw not in ("a1", "a2", "a3", "a4", "a5", "a6"):
                bounds = ACTION_RANGE.fullmatch(raw)
                if not bounds or bounds[1] > bounds[2]:
                    error = "普攻段位须为 a1～a6 或递增范围（如 a1-6）"
            elif kind == "heavy" and argument not in ("", "2"):
                error = "重击仅支持 z、z2 或 z*N"
        elif kind == "combo":
            summary["combo_count"] += 1
        elif kind == "wait":
            value = raw[2:-1].strip()
            if SECONDS.fullmatch(value) and isfinite(float(value)):
                token.seconds = float(value)
            else:
                error = "等待指令须为 w(非负秒数)，例如 w(1.0)"
        elif kind == "unknown":
            error = f"纯木桩模式不支持符号 {raw}"
        token.valid = error is None
        tokens.append(token)
        if error:
            errors.append(dict(step=token.step, line=token.line, column=token.column, text=raw, message=error))

    following = None
    for token in reversed(tokens):
        if token.kind == "swap" and token.valid:
            token.cancel_intro |= following is not None and following.text == "r"
        if token.kind not in PARALLEL_KINDS:
            following = token
    summary["step_count"] = len(tokens)
    return {"valid": not errors, "tokens": [t.model_dump() for t in tokens], "errors": errors,
            "summary": summary, "engine_ready": True}
