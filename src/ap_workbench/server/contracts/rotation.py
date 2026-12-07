"""DSL validation and simulation request contracts."""

from typing import Literal

from pydantic import Field

from ap_workbench.domain.common import Model
from ap_workbench.domain.rotation import RotationConfig, RotationToken
from ap_workbench.domain.team import TeamBuildConfig


class RotationInput(Model):
    script: str = Field(max_length=16_000)
    initial_slot: int = Field(default=1, ge=1, le=3)
    slot_count: int = Field(default=3, ge=1, le=3)


class RotationRequest(Model):
    team: TeamBuildConfig
    config: RotationConfig


class ValidationToken(RotationToken):
    kind: Literal["swap", "attack", "heavy", "kibo", "kibo_small", "skill", "combo", "wait", "unknown"]


class RotationIssue(Model):
    step: int
    line: int
    column: int
    text: str
    message: str


class RotationValidationSummary(Model):
    step_count: int
    q_count: int
    combo_count: int
    swap_count: int


class RotationValidationResponse(Model):
    valid: bool
    tokens: list[ValidationToken]
    errors: list[RotationIssue]
    summary: RotationValidationSummary
    engine_ready: bool
