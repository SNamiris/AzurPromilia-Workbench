"""DSL token validation without a registry."""

import pytest
from pydantic import ValidationError

from ap_workbench.domain.rotation import RotationConfig
from ap_workbench.engine.rotation.dsl import validate_rotation


@pytest.mark.parametrize(("script", "initial_slot", "slot_count"), [
    ("11", 2, 3), ("22", 1, 3), ("33", 1, 3), ("1!", 1, 3), ("3", 1, 2),
    ("q1", 1, 3), ("q2", 1, 3), ("q3", 1, 3), ("qs1", 1, 3), ("qs2", 1, 3),
    ("a7", 1, 3), ("z*0", 1, 3), ("w(-0.2)", 1, 3),
    ("d", 1, 3), ("p", 1, 3), ("c", 1, 3),
])
def test_dsl_rejects_invalid_tokens(script, initial_slot, slot_count):
    report = validate_rotation(script, initial_slot, slot_count)
    assert not report["valid"] and report["errors"]


def test_initial_slot_declaration_ignores_comments_and_keeps_action_steps():
    parsed = validate_rotation("\n # @1 非指令\n  @3 # @2 非指令\n e q 2! f", initial_slot=2)
    assert parsed["valid"] and parsed["initial_slot"] == 3
    assert parsed["summary"] == {"step_count": 4, "q_count": 1, "combo_count": 1, "swap_count": 1}
    assert [(token["step"], token["text"], token["active_slot"]) for token in parsed["tokens"]] == [
        (1, "e", 3), (2, "q", 3), (3, "2!", 2), (4, "f", 2),
    ]
    assert validate_rotation("e")["initial_slot"] == 1
    assert validate_rotation("# @1\ne", initial_slot=2)["initial_slot"] == 2
    assert RotationConfig(script=" # @1\n @3 e", initial_slot=1).initial_slot == 3
    assert RotationConfig(script="@1 e", initial_slot=99).initial_slot == 1


@pytest.mark.parametrize(("script", "count", "text", "step", "message"), [
    ("@ e", 3, "@", 0, "初始站场前缀须为 @1～@3"),
    ("@0 e", 3, "@0", 0, "初始站场前缀须为 @1～@3"),
    ("\n #行\n @4 e", 3, "@4", 0, "初始站场前缀须为 @1～@3"),
    ("@31 e", 3, "@31", 0, "初始站场前缀须为 @1～@3"),
    ("e @2 q", 3, "@2", 0, "@N 仅可写在脚本开头"),
    ("@1 @2 e", 3, "@2", 0, "只能指定一个初始站场前缀"),
    ("# 站场\n @3 e", 2, "@3", 0, "初始槽位 3 超出编队人数 2"),
    ("@3 3 e", 3, "3", 1, "已在 3 号位，禁止重复切人"),
])
def test_initial_slot_errors_include_exact_source_span(script, count, text, step, message):
    report = validate_rotation(script, slot_count=count)
    assert not report["valid"]
    error, = report["errors"]
    assert (error["step"], error["message"]) == (step, message)
    start = error["start"]
    assert script[start:error["end"]] == error["text"] == text
    assert error["line"] == 1 + script.count("\n", 0, start)
    assert error["column"] == start - script.rfind("\n", 0, start)


@pytest.mark.parametrize("settings", [{"kibo_auto_skill_mode": "MANUAL"}, {"kibo_passive_overrides": {}}])
def test_rotation_model_rejects_removed_kibo_settings(settings):
    with pytest.raises(ValidationError):
        RotationConfig(script="q", **settings)
