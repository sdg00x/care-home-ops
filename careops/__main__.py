"""
Usage:
    python -m careops --data data --out report.html --name "Willow Lodge"
"""
from __future__ import annotations

import argparse
from pathlib import Path

from . import insights, profitability, report, rota
from .models import load


def build(data: str, name: str) -> str:
    residents, staff, shifts, settings = load(data)
    cov = rota.coverage(residents, staff, shifts, settings)
    pay = rota.payroll(staff, shifts, settings)
    pkgs = profitability.packages(residents, staff, shifts, settings)
    found = insights.find(cov, pay, pkgs, staff, settings)
    return report.render(name, residents, settings, cov, pay, pkgs, found)


def main() -> None:
    ap = argparse.ArgumentParser(description="Care home rota and package profitability report")
    ap.add_argument("--data", default="data", help="folder with residents.csv, staff.csv, shifts.csv, settings.json")
    ap.add_argument("--out", default="report.html")
    ap.add_argument("--name", default="Willow Lodge Care Home")
    args = ap.parse_args()
    Path(args.out).write_text(build(args.data, args.name))
    print(f"Wrote {args.out}")


if __name__ == "__main__":
    main()
