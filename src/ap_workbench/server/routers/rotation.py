"""Parse, preprocess and simulate combat rotations."""

from fastapi import APIRouter

from ap_workbench.domain.combat import EnemyBuildConfig
from ap_workbench.domain.rotation import PreprocessReport, RotationFactorComparison, RotationResult
from ap_workbench.engine.combat.enemy import build_enemy, poise_profile
from ap_workbench.engine.rotation.dsl import validate_rotation
from ap_workbench.engine.rotation.service import compare_rotation_factors, preprocess_rotation, simulate_rotation

from ..contracts.common import INVALID_INPUT, UNAVAILABLE
from ..contracts.rotation import RotationEnemyResponse, RotationInput, RotationRequest, RotationValidationResponse
from ..state import State

router = APIRouter(prefix="/api/rotation", tags=["rotation"], responses=INVALID_INPUT)


@router.post("/validate", response_model=RotationValidationResponse)
def validate(request: RotationInput, state: State):
    report = validate_rotation(request.script, request.initial_slot, request.slot_count)
    return {**report, "engine_ready": state.registry is not None}


@router.post("/enemy-profile", response_model=RotationEnemyResponse, responses=UNAVAILABLE)
def rotation_enemy(config: EnemyBuildConfig, state: State):
    enemy = build_enemy(config, state.require_registry())
    return RotationEnemyResponse(name=enemy.name, level=enemy.level, enemy_type=enemy.enemy_type,
                                 enemy_poise_profile=poise_profile(enemy))


@router.post("/preprocess", response_model=PreprocessReport, responses=UNAVAILABLE)
def preprocess(request: RotationRequest, state: State):
    return preprocess_rotation(request.team, request.config, state.require_registry())


@router.post("/simulate", response_model=RotationResult, responses=UNAVAILABLE)
def simulate(request: RotationRequest, state: State):
    return simulate_rotation(request.team, request.config, state.require_registry())


@router.post("/compare-factors", response_model=RotationFactorComparison, responses=UNAVAILABLE)
def compare_rotation(request: RotationRequest, state: State):
    return compare_rotation_factors(request.team, request.config, state.require_registry())
