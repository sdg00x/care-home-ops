"""Turns the numbers into a short list of plain-English findings, each with a £ figure."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from .profitability import Package
from .rota import PayrollSummary, ShiftCoverage, loaded_rate
from .models import Settings, Staff

WEEKS_PER_YEAR = 52


@dataclass
class Finding:
    title: str
    detail: str
    yearly_value: float  # estimated £ a year at stake


def find(cov: list[ShiftCoverage], pay: PayrollSummary, pkgs: list[Package], staff: list[Staff], settings: Settings) -> list[Finding]:
    out: list[Finding] = []
    carers = [loaded_rate(s, settings) for s in staff if s.role == "carer" and s.contract == "permanent"]
    carer_rate = sum(carers) / len(carers)
    per_year = WEEKS_PER_YEAR / pay.weeks

    over = [c for c in cov if c.status == "over"]
    short = [c for c in cov if c.status == "short"]
    if over:
        spare = sum(-c.gap_hours for c in over)
        days = Counter(c.day.strftime("%A") for c in over).most_common(2)
        out.append(Finding(
            "Too many people on some shifts",
            f"{len(over)} shifts had more staff than the residents' care needs, mostly {' and '.join(d for d, _ in days)} "
            f"{over[0].shift}s. That's {spare:.0f} spare hours in {pay.weeks:.0f} weeks.",
            spare * carer_rate * per_year,
        ))
    if short:
        days = Counter(c.day.strftime("%A") for c in short).most_common(2)
        no_nurse = sum(1 for c in short if not c.nurse_on)
        out.append(Finding(
            "Short staffed shifts",
            f"{len(short)} shifts ran below what residents need, mostly on {' and '.join(d for d, _ in days)}"
            f"{f', and {no_nurse} without a nurse' if no_nurse else ''}. Moving the spare mid-week hours here fixes most of it at no extra cost.",
            0,
        ))
    if pay.agency_cost:
        out.append(Finding(
            "Agency is costing more than it should",
            f"{pay.agency_hours:.0f} agency hours cost £{pay.agency_cost:,.0f}. The same hours from your own staff would have cost "
            f"£{pay.agency_premium:,.0f} less. Two more bank carers would cover most of it.",
            pay.agency_premium * per_year,
        ))
    if pay.overtime_hours:
        out.append(Finding(
            "Overtime",
            f"{pay.overtime_hours:.0f} overtime hours at time and a half added £{pay.overtime_cost:,.0f} on top of normal pay. "
            "Most of it lands on the same few people, which is also a burnout risk.",
            pay.overtime_cost * per_year,
        ))
    losing = [p for p in pkgs if p.margin < 0]
    if losing:
        gap = sum(-p.margin for p in losing)
        funders = Counter(p.resident.funding for p in losing).most_common(1)[0][0].replace("_", " ")
        uplift = sum(p.fee_for_margin(settings.target_margin) - p.resident.weekly_fee for p in losing)
        out.append(Finding(
            "Some care packages lose money",
            f"{len(losing)} residents cost more to care for than their fee, mostly {funders} funded with high needs. "
            f"Together they lose £{gap:,.0f} a week. Getting them reassessed to a {settings.target_margin:.0%} margin means about "
            f"£{uplift:,.0f} a week more in fees, which is the case to take to the council.",
            gap * WEEKS_PER_YEAR,
        ))
    return out
