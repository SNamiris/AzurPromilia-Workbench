"""Loop ranges identify original actions and survive script expansion."""

import pytest

from ap_workbench.domain.rotation import RotationConfig
from ap_workbench.engine.rotation.actions import _commands, _expanded
from ap_workbench.engine.rotation.dsl import validate_rotation


def test_loop_does_not_count_delimiters_or_comments_as_steps():
    report = validate_rotation("# 注释 [ ]\n@2[e qr]1", initial_slot=1)

    assert report["valid"]
    assert report["initial_slot"] == 2
    assert report["loop"] == {"start_step": 1, "end_step": 3}
    assert report["summary"] == {"step_count": 4, "q_count": 1, "combo_count": 0, "swap_count": 1}
    assert [(token["step"], token["text"], token["active_slot"]) for token in report["tokens"]] == [
        (1, "e", 2), (2, "q", 2), (3, "r", 2), (4, "1", 1),
    ]
    assert RotationConfig(script="@2[e qr]1", initial_slot=1).initial_slot == 2
    assert validate_rotation("@2 e q")["loop"] is None


@pytest.mark.parametrize(("script", "position", "message"), [
    ("e [] q", 3, "循环段至少包含一个动作"),
    ("[ # 注释\n]", 7, "循环段至少包含一个动作"),
    ("e [r q", 2, "循环段缺少右方括号 ]"),
    ("e r] q", 3, "循环段缺少左方括号 ["),
    ("[e [r] q]", 3, "循环段不能嵌套"),
    ("[e] q [r]", 6, "只能指定一个循环段"),
    ("[@2 e]", 1, "@N 仅可写在脚本开头"),
])
def test_invalid_loop_reports_the_source_range(script, position, message):
    report = validate_rotation(script)

    assert not report["valid"]
    assert report["loop"] is None
    error, = report["errors"]
    assert error["start"] == position
    assert error["text"] == script[position:error["end"]]
    assert error["line"] == 1 + script.count("\n", 0, position)
    assert error["column"] == position - script.rfind("\n", 0, position)
    assert error["message"] == message


def test_expanded_loop_keeps_action_parts_and_inserted_combos_with_their_original_step():
    config = RotationConfig(script="@2 e [a1-3 z*2] q", combo_insertions=[1, 3, 4])
    report = validate_rotation(config.script)
    assert report["loop"] == {"start_step": 2, "end_step": 3}

    commands = _commands(config, slot_count=3, validator=None)
    expanded = _expanded(commands, config.initial_slot, loop=report["loop"])

    assert expanded == "@2 e f [ a1 a2 a3 z*1 z*1 f ] q f"
    replay = validate_rotation(expanded)
    assert replay["valid"]
    assert replay["loop"] == {"start_step": 3, "end_step": 8}


def test_expanded_loop_does_not_turn_the_outro_lookahead_into_an_explicit_cancel():
    config = RotationConfig(script="@2 [1 w(0.5) 2] r")
    parsed = validate_rotation(config.script)
    commands = _commands(config, slot_count=3, validator=None)

    assert _expanded(commands, 2, loop=parsed["loop"]) == "@2 [ 1 w(0.5) 2 ] r"
