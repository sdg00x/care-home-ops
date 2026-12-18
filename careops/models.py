"""Plain data classes and CSV loading. No pandas needed, so it runs anywhere."""
from __future__ import annotations

import csv
import json
from dataclasses import dataclass
from datetime import date
from pathlib import Path


@dataclass(frozen=True)
class Resident:
    id: str
    room: str
    funding: str  # "private", "local_authority", "nhs_chc"
    weekly_fee: float
    dependency: str  # "low", "medium", "high", "very_high"
    care_hours_per_week: float  # assessed one-to-one care hours


@dataclass(frozen=True)
class Staff:
    id: str
    name: str
    role: str  # "carer", "senior", "nurse"
    contract: str  # "permanent", "bank", "agency"
    hourly_rate: float
    contracted_hours: float  # per week, 0 for bank and agency


@dataclass(frozen=True)
class Shift:
    day: date
    shift: str  # "early", "late", "night"
    staff_id: str
    hours: float


@dataclass(frozen=True)
class Settings:
    beds: int
    on_cost_rate: float  # employer NI, pension, holiday pay on top of the hourly rate
    overhead_per_bed_week: float  # food, utilities, laundry, insurance, maintenance
    target_margin: float
    # share of the day's needed care hours that falls on each shift
    shift_weights: dict[str, float]
    # staff hours on shift that become hands-on care (the rest is handover, meds rounds, notes)
    direct_care_ratio: float
    # Minimum headcount on any shift, whatever the dependency maths says
    min_staff: dict[str, int]


def _rows(path: Path):
    with path.open(newline="") as f:
        yield from csv.DictReader(f)


def load(folder: str | Path) -> tuple[list[Resident], list[Staff], list[Shift], Settings]:
    folder = Path(folder)
    residents = [
        Resident(r["id"], r["room"], r["funding"], float(r["weekly_fee"]), r["dependency"], float(r["care_hours_per_week"]))
        for r in _rows(folder / "residents.csv")
    ]
    staff = [
        Staff(r["id"], r["name"], r["role"], r["contract"], float(r["hourly_rate"]), float(r["contracted_hours"]))
        for r in _rows(folder / "staff.csv")
    ]
    shifts = [
        Shift(date.fromisoformat(r["date"]), r["shift"], r["staff_id"], float(r["hours"]))
        for r in _rows(folder / "shifts.csv")
    ]
    raw = json.loads((folder / "settings.json").read_text())
    settings = Settings(**raw)
    return residents, staff, shifts, settings
