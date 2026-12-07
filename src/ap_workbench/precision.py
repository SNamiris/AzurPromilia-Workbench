"""Single-precision operations and the game's integer conversions."""

import math

import numpy as np


def f32(value) -> np.float32:
    return np.float32(value)


def f32_add(left, right) -> np.float32:
    return f32(left) + f32(right)


def f32_sub(left, right) -> np.float32:
    return f32(left) - f32(right)


def f32_mul(left, right) -> np.float32:
    return f32(left) * f32(right)


def f32_div(left, right) -> np.float32:
    return f32(left) / f32(right)


def f32_clamp(value, minimum, maximum) -> np.float32:
    return np.clip(f32(value), f32(minimum), f32(maximum))


def bankers_round(value) -> int:
    return int(np.rint(f32(value)))


def trunc_zero(value) -> int:
    return int(np.trunc(f32(value)))


def lua_round(value) -> int:
    """Client Lua math.round(v) = math.floor(v + 0.5) (src/core/mathExr.lua)."""
    return math.floor(float(f32(value)) + 0.5)


def bp_to_f32(value) -> np.float32:
    return f32_div(value, 10_000)


def to_i32(raw: int) -> int:
    if not -(2**31) <= raw < 2**32:
        raise ValueError(f"Value outside int32/uint32 range: {raw}")
    return raw - 2**32 if raw >= 2**31 else raw
