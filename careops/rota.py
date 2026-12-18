"""Rota and payroll efficiency: are the right number of people on each shift, and what is it costing?"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date

from .models import Resident, Settings, Shift, Staff

SHIFTS = ("early", "late", "night")


def loaded_rate(s: Staff, settings: Settings) -> float:
    """What an hour really costs. Agency rates already include on-costs."""
    return s.hourly_rate if s.contract == "agency" else s.hourly_rate * (1 + settings.on_cost_rate)


@dataclass
class ShiftCoverage:
    day: date
    shift: str
    headcount: int
    nurse_on: bool
    staff_hours: float
    needed_hours: float  # staff hours needed to deliver the assessed care
    min_headcount: int
    agency_hours: float
    cost: float

    @property
    def gap_hours(self) -> float:
        """Positive means short staffed, negative means over."""
        return round(self.needed_hours - self.staff_hours, 1)

    @property
    def status(self) -> str:
        if not self.nurse_on or self.headcount < self.min_headcount or self.gap_hours > 4:
            return "short"
        if self.gap_hours < -8:
            return "over"
        return "ok"


def needed_staff_hours(residents: list[Resident], settings: Settings) -> dict[str, float]:
    """Turn assessed care hours into staff hours needed per shift, per day."""
    daily_care = sum(r.care_hours_per_week for r in residents) / 7
    return {s: daily_care * w / settings.direct_care_ratio for s, w in settings.shift_weights.items()}


def coverage(residents: list[Resident], staff: list[Staff], shifts: list[Shift], settings: Settings) -> list[ShiftCoverage]:
    by_id = {s.id: s for s in staff}
    need = needed_staff_hours(residents, settings)
    grouped: dict[tuple[date, str], list[Shift]] = defaultdict(list)
    for sh in shifts:
        grouped[(sh.day, sh.shift)].append(sh)

    days = sorted({sh.day for sh in shifts})
    out = []
    for d in days:
        for name in SHIFTS:
            rows = grouped.get((d, name), [])
            # nurses run meds and clinical work, so care cover counts carers and seniors only
            care = [r for r in rows if by_id[r.staff_id].role != "nurse"]
            out.append(ShiftCoverage(
                day=d,
                shift=name,
                headcount=len(care),
                nurse_on=any(by_id[r.staff_id].role == "nurse" for r in rows),
                staff_hours=sum(r.hours for r in care),
                needed_hours=round(need[name], 1),
                min_headcount=settings.min_staff[name],
                agency_hours=sum(r.hours for r in rows if by_id[r.staff_id].contract == "agency"),
                cost=sum(r.hours * loaded_rate(by_id[r.staff_id], settings) for r in rows),
            ))
    return out


@dataclass
class PayrollSummary:
    weeks: float
    total_cost: float
    agency_cost: float
    agency_hours: float
    agency_premium: float  # extra paid versus the same hours at permanent rates
    overtime_hours: float
    overtime_cost: float
    hours_by_contract: dict[str, float]
    cost_by_week: list[tuple[date, float, float]]  # week start, total, agency


def payroll(staff: list[Staff], shifts: list[Shift], settings: Settings) -> PayrollSummary:
    by_id = {s.id: s for s in staff}
    days = sorted({sh.day for sh in shifts})
    weeks = max(1, len(days)) / 7

    # Average permanent loaded rate per role, to price what agency hours "should" cost
    perm_rates: dict[str, list[float]] = defaultdict(list)
    for s in staff:
        if s.contract == "permanent":
            perm_rates[s.role].append(loaded_rate(s, settings))
    perm_avg = {role: sum(v) / len(v) for role, v in perm_rates.items()}

    total = agency = agency_hours = premium = 0.0
    by_contract: dict[str, float] = defaultdict(float)
    worked_per_week: dict[tuple[str, int], float] = defaultdict(float)
    weekly: dict[date, list[float]] = defaultdict(lambda: [0.0, 0.0])

    for sh in shifts:
        s = by_id[sh.staff_id]
        cost = sh.hours * loaded_rate(s, settings)
        total += cost
        by_contract[s.contract] += sh.hours
        wk = days[0].toordinal() + ((sh.day.toordinal() - days[0].toordinal()) // 7) * 7
        weekly[date.fromordinal(wk)][0] += cost
        if s.contract == "agency":
            agency += cost
            agency_hours += sh.hours
            premium += cost - sh.hours * perm_avg.get(s.role, loaded_rate(s, settings))
            weekly[date.fromordinal(wk)][1] += cost
        worked_per_week[(s.id, (sh.day.toordinal() - days[0].toordinal()) // 7)] += sh.hours

    overtime_hours = overtime_cost = 0.0
    for (sid, _), hours in worked_per_week.items():
        s = by_id[sid]
        if s.contract == "permanent" and hours > s.contracted_hours:
            extra = hours - s.contracted_hours
            overtime_hours += extra
            # typical care home overtime is paid at 1.5x
            overtime_cost += extra * s.hourly_rate * 0.5 * (1 + settings.on_cost_rate)
    total += overtime_cost

    return PayrollSummary(
        weeks=weeks,
        total_cost=total,
        agency_cost=agency,
        agency_hours=agency_hours,
        agency_premium=premium,
        overtime_hours=overtime_hours,
        overtime_cost=overtime_cost,
        hours_by_contract=dict(by_contract),
        cost_by_week=[(k, v[0], v[1]) for k, v in sorted(weekly.items())],
    )
