"""Package profitability: does each resident's weekly fee cover what it costs to care for them?"""
from __future__ import annotations

from dataclasses import dataclass

from .models import Resident, Settings, Shift, Staff
from .rota import loaded_rate


@dataclass
class Package:
    resident: Resident
    care_cost: float
    overhead: float

    @property
    def cost(self) -> float:
        return self.care_cost + self.overhead

    @property
    def margin(self) -> float:
        return self.resident.weekly_fee - self.cost

    @property
    def margin_pct(self) -> float:
        return self.margin / self.resident.weekly_fee if self.resident.weekly_fee else 0.0

    def fee_for_margin(self, target: float) -> float:
        """Weekly fee needed to hit the target margin."""
        return self.cost / (1 - target)


def cost_per_care_hour(staff: list[Staff], shifts: list[Shift], settings: Settings) -> float:
    """Real cost of one hour of hands-on care, using the actual rota mix (agency included)."""
    by_id = {s.id: s for s in staff}
    hours = sum(sh.hours for sh in shifts)
    cost = sum(sh.hours * loaded_rate(by_id[sh.staff_id], settings) for sh in shifts)
    return (cost / hours) / settings.direct_care_ratio


def packages(residents: list[Resident], staff: list[Staff], shifts: list[Shift], settings: Settings) -> list[Package]:
    rate = cost_per_care_hour(staff, shifts, settings)
    # Shared staffing (night cover, handovers, activities) is spread evenly across residents
    days = len({sh.day for sh in shifts}) or 7
    total_weekly_staff = sum(sh.hours * loaded_rate({s.id: s for s in staff}[sh.staff_id], settings) for sh in shifts) / (days / 7)
    direct = sum(r.care_hours_per_week for r in residents) * rate
    shared_each = max(0.0, total_weekly_staff - direct) / max(1, len(residents))
    return sorted(
        (Package(r, care_cost=r.care_hours_per_week * rate + shared_each, overhead=settings.overhead_per_bed_week) for r in residents),
        key=lambda p: p.margin_pct,
    )
