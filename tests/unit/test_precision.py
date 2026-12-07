"""Single-precision arithmetic and game rounding rules."""

import numpy as np
import pytest

from ap_workbench.precision import (
    bankers_round, bp_to_f32, f32, f32_add, f32_clamp, f32_div, f32_mul, f32_sub, lua_round, to_i32, trunc_zero,
)


@pytest.mark.parametrize(("value", "expected"), [(2.5, 2), (3.5, 4), (-2.5, -2), (-3.5, -4),
                                                (635.0322, 635), (2436.824, 2437), (15966.094727, 15966)])
def test_bankers_round(value, expected):
    assert bankers_round(value) == expected


def test_float32_and_int32():
    assert isinstance(f32(3), np.float32)
    assert all(isinstance(op(3, 2), np.float32) for op in (f32_add, f32_sub, f32_mul, f32_div))
    assert f32_clamp(2, 0, 1) == f32(1)
    assert trunc_zero(2904.84) == 2904
    assert trunc_zero(-2904.84) == -2904
    assert trunc_zero(15966.094727) == 15966
    assert (lua_round(2.5), lua_round(7882.6177)) == (3, 7883)
    assert bp_to_f32(2280) == f32(0.228)
    assert [to_i32(x) for x in (4294957296, 4294967254, 4294967270, 4294967295)] == [-10000, -42, -26, -1]
