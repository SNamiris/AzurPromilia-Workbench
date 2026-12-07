"""DSL token validation without a registry."""

import pytest

from ap_workbench.engine.rotation.dsl import validate_rotation


@pytest.mark.parametrize(("script", "initial_slot", "slot_count"), [
    ("11", 2, 3), ("22", 1, 3), ("33", 1, 3), ("1!", 1, 3), ("3", 1, 2),
    ("q1", 1, 3), ("q2", 1, 3), ("q3", 1, 3),
    ("a7", 1, 3), ("z*0", 1, 3), ("w(-0.2)", 1, 3),
    ("d", 1, 3), ("p", 1, 3), ("c", 1, 3),
])
def test_dsl_rejects_invalid_tokens(script, initial_slot, slot_count):
    report = validate_rotation(script, initial_slot, slot_count)
    assert not report["valid"] and report["errors"]
