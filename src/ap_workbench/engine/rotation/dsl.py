"""Tokenize and validate the rotation DSL."""

import re
from bisect import bisect_right
from math import isfinite

from ...domain.rotation import INITIAL_SLOT_PREFIX, LEADING_TRIVIA, RotationToken

LEXEME = re.compile(
    r"(?P<space>\s+)|(?P<comment>#[^\n]*)|(?P<prefix>@[^\s#@\[\]]*)|(?P<loop>\[|\])|(?P<swap>[0-9]!?)|"
    r"(?P<attack>a(?:\*[0-9]*|[0-9]+(?:-[0-9]+)?)?)|"
    r"(?P<heavy>z(?:\*[0-9]*|[0-9]+)?)|(?P<kibo>q[0-9]*)|"
    r"(?P<skill>[er])|(?P<combo>[fF])|(?P<wait>w\([^\n)]*\)|w)|(?P<unknown>[^\s#])"
)
SECONDS = re.compile(r"(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)")
ACTION_RANGE = re.compile(r"a([1-6])-([1-6])")

class RotationValidationError(ValueError):
    def __init__(self, errors):
        self.errors = errors
        super().__init__("；".join(error["message"] for error in errors))

def validate_rotation(script: str, initial_slot: int = 1, slot_count: int = 3) -> dict:
    leading = LEADING_TRIVIA.match(script).end()
    prefix = INITIAL_SLOT_PREFIX.match(script, leading)
    if prefix:
        initial_slot = int(prefix[1])
    active = initial_slot
    tokens, errors = [], []
    summary = dict(step_count=0, q_count=0, combo_count=0, swap_count=0)
    newlines = [-1, *(m.start() for m in re.finditer("\n", script))]
    seen_prefix = False
    seen_loop = False
    loop_openings = []
    loop = None

    def issue(step, start, end, message):
        line = bisect_right(newlines, start - 1)
        errors.append(dict(step=step, line=line, column=start - newlines[line - 1], start=start, end=end,
                           text=script[start:end], message=message))

    if not 1 <= active <= slot_count and (prefix or script[leading:leading + 1] != "@"):
        issue(0, *(prefix.span() if prefix else (0, 0)), f"初始槽位 {active} 超出编队人数 {slot_count}")

    for match in LEXEME.finditer(script):
        kind, raw = match.lastgroup, match[0]
        if kind in ("space", "comment"):
            continue
        start, end = match.span()
        if kind == "prefix":
            if not INITIAL_SLOT_PREFIX.fullmatch(raw):
                issue(0, start, end, "初始站场前缀须为 @1～@3")
            elif seen_prefix:
                issue(0, start, end, "只能指定一个初始站场前缀")
            elif tokens or seen_loop:
                issue(0, start, end, "@N 仅可写在脚本开头")
            seen_prefix = True
            continue
        if kind == "loop":
            step = len(tokens) + 1
            if raw == "[":
                if loop_openings:
                    issue(step, start, end, "循环段不能嵌套")
                elif seen_loop:
                    issue(step, start, end, "只能指定一个循环段")
                loop_openings.append((step, start))
                seen_loop = True
            elif not loop_openings:
                issue(step, start, end, "循环段缺少左方括号 [")
            else:
                start_step, _ = loop_openings.pop()
                if start_step == step:
                    issue(step, start, end, "循环段至少包含一个动作")
                elif not loop_openings:
                    loop = {"start_step": start_step, "end_step": step - 1}
            continue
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
            issue(token.step, start, end, error)

    for step, start in loop_openings:
        issue(step, start, start + 1, "循环段缺少右方括号 ]")

    following = None
    for token in reversed(tokens):
        if token.kind == "swap" and token.valid:
            token.cancel_intro |= following is not None and following.text == "r"
        if token.kind != "kibo":
            following = token
    summary["step_count"] = len(tokens)
    return {"valid": not errors, "initial_slot": initial_slot, "tokens": [t.model_dump() for t in tokens], "errors": errors,
            "summary": summary, "engine_ready": True, "loop": loop if not errors else None}


def validate_rotation_config(config, slot_count):
    parsed = validate_rotation(config.script, config.initial_slot, slot_count)
    if parsed["errors"]:
        raise RotationValidationError(parsed["errors"])
    if any(step > parsed["summary"]["step_count"] for step in config.combo_insertions):
        raise ValueError("合击插入步位超出原始轴")
    return parsed
