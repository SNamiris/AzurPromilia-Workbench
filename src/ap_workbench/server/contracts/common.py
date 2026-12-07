"""Shared transport records and error responses."""

from typing import Literal

from ap_workbench.domain.common import Model


class ErrorResponse(Model):
    detail: str


class HealthResponse(Model):
    status: Literal["ok"]
    data_version: str | None
    schema_version: str | None
    registry_ready: bool
    frontend_built: bool


class CrownAptitude(Model):
    score: int
    label: str


BAD_REQUEST = {400: {"model": ErrorResponse, "description": "Invalid or protected preset name"}}
NOT_FOUND = {404: {"model": ErrorResponse, "description": "Preset not found"}}
INVALID_INPUT = {422: {"model": ErrorResponse, "description": "Invalid input"}}
UNAVAILABLE = {503: {"model": ErrorResponse, "description": "Registry or preset storage unavailable"}}
