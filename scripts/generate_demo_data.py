"""Makes 4 weeks of realistic but completely made-up data for a 42-bed care home.

    python scripts/generate_demo_data.py

Nobody in this data is real. Rates are in line with UK care homes in 2026.
"""
from __future__ import annotations

import csv
import json
import random
from datetime import date, timedelta
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "data"
rng = random.Random(42)

FIRST = ["Abi", "Ben", "Chloe", "Dami", "Ellie", "Femi", "Grace", "Hassan", "Ines", "Jade", "Kofi", "Lena", "Marco", "Nia",
         "Omar", "Priya", "Rosa", "Sam", "Tolu", "Uma", "Vic", "Wale", "Yasmin", "Zara", "Ade", "Bea", "Cal", "Dee", "Esi",
         "Fola", "Gita", "Hana", "Ivy", "Joe", "Kemi", "Lola", "Mo", "Nora", "Ola", "Pat", "Rae", "Sade", "Tom", "Val"]

DEP = {"low": (8, 12), "medium": (14, 20), "high": (22, 28), "very_high": (30, 38)}


def residents():
    rows = []
    for i in range(38):  # 38 of 42 beds filled
        funding = rng.choices(["private", "local_authority", "nhs_chc"], [0.45, 0.45, 0.10])[0]
        dep = rng.choices(list(DEP), [0.2, 0.4, 0.3, 0.1])[0]
        if funding == "nhs_chc":
            dep = rng.choice(["high", "very_high"])
        hours = round(rng.uniform(*DEP[dep]), 1)
        if funding == "private":
            fee = rng.choice([1295, 1350, 1395, 1450, 1495])
        elif funding == "local_authority":
            fee = rng.choice([845, 880, 910, 935])  # council rates don't move much with dependency
        else:
            fee = rng.choice([1180, 1240])
        rows.append({"id": f"R{i + 1:02d}", "room": str(101 + i), "funding": funding, "weekly_fee": fee,
                     "dependency": dep, "care_hours_per_week": hours})
    return rows


def staff():
    rows, n = [], 0

    def add(role, contract, rate, hours):
        nonlocal n
        n += 1
        rows.append({"id": f"S{n:02d}", "name": f"{FIRST[(n - 1) % len(FIRST)]} {chr(65 + (n * 7) % 26)}.", "role": role,
                     "contract": contract, "hourly_rate": rate, "contracted_hours": hours})

    for _ in range(5): add("nurse", "permanent", round(rng.uniform(23.5, 25.5), 2), 37.5)
    for _ in range(6): add("senior", "permanent", round(rng.uniform(13.9, 14.6), 2), 37.5)
    for _ in range(26): add("carer", "permanent", round(rng.uniform(12.75, 13.4), 2), rng.choice([22.5, 30, 37.5, 37.5]))
    for _ in range(5): add("carer", "bank", round(rng.uniform(13.0, 13.5), 2), 0)
    for _ in range(6): add("carer", "agency", round(rng.uniform(23.0, 26.0), 2), 0)
    for _ in range(2): add("nurse", "agency", round(rng.uniform(44.0, 48.0), 2), 0)
    return rows


def shifts(staff_rows, start: date, days: int):
    out = []
    by_contract = lambda role, c: [s for s in staff_rows if s["role"] in role and s["contract"] == c]
    plan = {"early": (7.5, 9), "late": (7.5, 7), "night": (10.0, 3)}  # hours, carers on shift
    for d in range(days):
        day = start + timedelta(days=d)
        week_hours = {s["id"]: 0.0 for s in staff_rows} if d % 7 == 0 else week_hours  # noqa: F821
        on_today: set[str] = set()
        for name, (hrs, carers) in plan.items():
            # managers over-roster mid-week earlies and under-roster weekends
            headcount = carers + (2 if name == "early" and day.weekday() in (1, 2) else 0) - (1 if day.weekday() >= 5 and name != "night" else 0)
            team = []
            # 1 nurse per shift
            nurses = [s for s in by_contract(("nurse",), "permanent") if s["id"] not in on_today and week_hours[s["id"]] + hrs <= s["contracted_hours"] + 10]
            team.append(rng.choice(nurses) if nurses and rng.random() > 0.15 else rng.choice(by_contract(("nurse",), "agency")))
            pool = [s for s in by_contract(("carer", "senior"), "permanent") if s["id"] not in on_today]
            rng.shuffle(pool)
            pool.sort(key=lambda s: week_hours[s["id"]] / max(1, s["contracted_hours"]))
            for s in pool:
                if len(team) - 1 >= headcount: break
                # some staff pick up overtime
                limit = s["contracted_hours"] + (7.5 if rng.random() < 0.25 else 0)
                if week_hours[s["id"]] + hrs <= limit: team.append(s)
            # sickness: someone drops out, covered by agency most of the time
            if rng.random() < 0.3 and len(team) > 2:
                team.pop(rng.randrange(1, len(team)))
            while len(team) - 1 < headcount:
                if rng.random() < 0.25: break  # couldn't get cover, shift runs short
                bank = [s for s in by_contract(("carer",), "bank") if s["id"] not in on_today and s not in team]
                if bank and rng.random() < 0.25: team.append(rng.choice(bank)); continue
                ag = [s for s in by_contract(("carer",), "agency") if s not in team]
                team.append(rng.choice(ag))
            for s in team:
                on_today.add(s["id"])
                week_hours[s["id"]] += hrs
                out.append({"date": day.isoformat(), "shift": name, "staff_id": s["id"], "hours": hrs})
    return out


def write(name, rows):
    with (OUT / name).open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    r, s = residents(), staff()
    write("residents.csv", r)
    write("staff.csv", s)
    write("shifts.csv", shifts(s, date(2026, 11, 16), 28))
    (OUT / "settings.json").write_text(json.dumps({
        "beds": 42,
        "on_cost_rate": 0.21,
        "overhead_per_bed_week": 265,
        "target_margin": 0.15,
        "shift_weights": {"early": 0.45, "late": 0.35, "night": 0.20},
        "direct_care_ratio": 0.75,
        "min_staff": {"early": 6, "late": 5, "night": 3},
    }, indent=2))
    print(f"Wrote demo data to {OUT}")
