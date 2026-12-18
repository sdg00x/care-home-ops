from datetime import date
from pathlib import Path

import pytest

from careops import insights, profitability, rota
from careops.__main__ import build
from careops.models import Resident, Settings, Shift, Staff, load

DATA = Path(__file__).resolve().parent.parent / "data"

SETTINGS = Settings(
    beds=4, on_cost_rate=0.2, overhead_per_bed_week=200, target_margin=0.15,
    shift_weights={"early": 0.5, "late": 0.3, "night": 0.2}, direct_care_ratio=0.75,
    min_staff={"early": 1, "late": 1, "night": 1},
)
STAFF = [
    Staff("N1", "Nurse A.", "nurse", "permanent", 25.0, 37.5),
    Staff("C1", "Carer B.", "carer", "permanent", 12.5, 15.0),
    Staff("A1", "Agency C.", "carer", "agency", 24.0, 0),
]
RESIDENTS = [
    Resident("R1", "101", "private", 1400, "low", 10),
    Resident("R2", "102", "local_authority", 850, "very_high", 35),
]


def test_agency_rate_is_not_loaded_twice():
    assert rota.loaded_rate(STAFF[1], SETTINGS) == pytest.approx(15.0)
    assert rota.loaded_rate(STAFF[2], SETTINGS) == 24.0


def test_need_follows_assessed_hours():
    need = rota.needed_staff_hours(RESIDENTS, SETTINGS)
    daily = 45 / 7
    assert need["early"] == pytest.approx(daily * 0.5 / 0.75)
    assert sum(need.values()) == pytest.approx(daily / 0.75)


def test_shift_without_nurse_is_short():
    d = date(2026, 12, 7)
    shifts = [Shift(d, "early", "C1", 7.5), Shift(d, "early", "A1", 7.5), Shift(d, "late", "N1", 7.5), Shift(d, "late", "C1", 7.5)]
    cov = {c.shift: c for c in rota.coverage(RESIDENTS, STAFF, shifts, SETTINGS)}
    assert cov["early"].status == "short"  # two carers but no nurse
    assert cov["early"].headcount == 2
    assert cov["night"].headcount == 0 and cov["night"].status == "short"
    assert cov["early"].agency_hours == 7.5


def test_overtime_and_agency_premium():
    d = date(2026, 12, 7)
    shifts = [Shift(d.replace(day=7 + i), "early", "C1", 7.5) for i in range(3)] + [Shift(d, "late", "A1", 10)]
    pay = rota.payroll(STAFF, shifts, SETTINGS)
    assert pay.overtime_hours == 7.5  # 22.5 worked on a 15 hour contract
    assert pay.overtime_cost == pytest.approx(7.5 * 12.5 * 0.5 * 1.2)
    assert pay.agency_premium == pytest.approx(10 * (24 - 15))


def test_package_maths():
    p = profitability.Package(RESIDENTS[1], care_cost=900, overhead=200)
    assert p.margin == -250
    assert p.fee_for_margin(0.15) == pytest.approx(1100 / 0.85)


def test_staff_cost_is_fully_shared_across_packages():
    residents, staff, shifts, settings = load(DATA)
    pkgs = profitability.packages(residents, staff, shifts, settings)
    weeks = len({s.day for s in shifts}) / 7
    by_id = {s.id: s for s in staff}
    weekly_staff = sum(s.hours * rota.loaded_rate(by_id[s.staff_id], settings) for s in shifts) / weeks
    assert sum(p.care_cost for p in pkgs) == pytest.approx(weekly_staff, rel=1e-6)


def test_demo_data_tells_the_story():
    residents, staff, shifts, settings = load(DATA)
    cov = rota.coverage(residents, staff, shifts, settings)
    pay = rota.payroll(staff, shifts, settings)
    pkgs = profitability.packages(residents, staff, shifts, settings)
    titles = [f.title for f in insights.find(cov, pay, pkgs, staff, settings)]
    assert "Some care packages lose money" in titles
    assert all(p.resident.funding != "private" for p in pkgs if p.margin < 0)


def test_report_renders():
    html = build(str(DATA), "Test Home")
    assert html.startswith("<!doctype html>")
    assert "Test Home" in html and "<svg" in html
