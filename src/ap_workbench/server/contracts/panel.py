"""Transport fields added to panel and factor comparison results."""

from ap_workbench.domain.common import Model
from ap_workbench.domain.stats import Stage1Bucket
from ap_workbench.domain.team import FactorComparisonReport, TeamStaticSnapshot

from .common import CrownAptitude


class SlotExtras(Model):
    crown_aptitude: CrownAptitude | None
    kibo_offline_stage1: Stage1Bucket | None


class PanelResponse(TeamStaticSnapshot):
    slot_extras: list[SlotExtras]


class ComparisonResponse(FactorComparisonReport):
    slot_extras: list[SlotExtras]
