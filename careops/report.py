"""Renders everything as one self-contained HTML page with inline SVG charts."""
from __future__ import annotations

from datetime import timedelta
from html import escape

from .insights import Finding
from .models import Resident, Settings
from .profitability import Package
from .rota import SHIFTS, PayrollSummary, ShiftCoverage

ACCENT, INK, MUTED, LINE, SOFT = "#f26a1b", "#14161a", "#6b7280", "#eceef1", "#f6f7f9"
GREY = "#9ca3af"


def gbp(v: float) -> str:
    return f"-£{abs(v):,.0f}" if v < 0 else f"£{v:,.0f}"


def rota_strip(cov: list[ShiftCoverage]) -> str:
    days = sorted({c.day for c in cov})
    cell, gap, left, top = 22, 4, 52, 22
    w = left + len(days) * (cell + gap)
    h = top + len(SHIFTS) * (cell + gap) + 24
    colour = {"short": ACCENT, "over": INK, "ok": "#e5e7eb"}
    parts = [f'<svg viewBox="0 0 {w} {h}" width="100%" role="img" aria-label="Rota coverage by shift">']
    for i, d in enumerate(days):
        x = left + i * (cell + gap)
        if d.weekday() == 0 or i == 0:
            parts.append(f'<text x="{x}" y="12" font-size="10" fill="{MUTED}">{d.strftime("%d %b")}</text>')
    for j, s in enumerate(SHIFTS):
        y = top + j * (cell + gap)
        parts.append(f'<text x="0" y="{y + 15}" font-size="11" fill="{MUTED}">{s.title()}</text>')
        for i, d in enumerate(days):
            c = next(c for c in cov if c.day == d and c.shift == s)
            x = left + i * (cell + gap)
            tip = f"{d:%a %d %b} {s}: {c.headcount} carers, {c.staff_hours:.0f}h on vs {c.needed_hours:.0f}h needed{'' if c.nurse_on else ', NO NURSE'}"
            parts.append(f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="5" fill="{colour[c.status]}"><title>{escape(tip)}</title></rect>')
    ly = h - 6
    for k, (label, col) in enumerate([("Short", ACCENT), ("Over-staffed", INK), ("About right", "#e5e7eb")]):
        x = left + k * 120
        parts.append(f'<rect x="{x}" y="{ly - 10}" width="10" height="10" rx="3" fill="{col}"/><text x="{x + 16}" y="{ly}" font-size="11" fill="{MUTED}">{label}</text>')
    parts.append("</svg>")
    return "".join(parts)


def weekly_bars(pay: PayrollSummary) -> str:
    rows = pay.cost_by_week
    top = max(t for _, t, _ in rows) * 1.1
    w, h, left, bw, pad = 420, 200, 44, 56, 12
    parts = [f'<svg viewBox="0 {-pad} {w} {h + 30 + pad}" width="100%" role="img" aria-label="Staff cost by week">']
    for k in range(0, 4):
        v = top * k / 3
        y = h - (v / top) * h
        parts.append(f'<line x1="{left}" x2="{w}" y1="{y}" y2="{y}" stroke="{LINE}"/><text x="0" y="{y + 4}" font-size="10" fill="{MUTED}">£{v / 1000:.0f}k</text>')
    for i, (wk, total, agency) in enumerate(rows):
        x = left + 20 + i * (bw + 30)
        th, ah = total / top * h, agency / top * h
        parts.append(f'<rect x="{x}" y="{h - th}" width="{bw}" height="{th - ah}" rx="4" fill="#d1d5db"><title>Own staff {gbp(total - agency)}</title></rect>')
        parts.append(f'<rect x="{x}" y="{h - ah}" width="{bw}" height="{ah}" fill="{ACCENT}"><title>Agency {gbp(agency)}</title></rect>')
        parts.append(f'<text x="{x + bw / 2}" y="{h + 16}" font-size="10" fill="{MUTED}" text-anchor="middle">w/c {wk:%d %b}</text>')
    parts.append(f'<rect x="{left}" y="{h + 22}" width="10" height="8" fill="#d1d5db"/><text x="{left + 14}" y="{h + 30}" font-size="10" fill="{MUTED}">Own staff</text>')
    parts.append(f'<rect x="{left + 80}" y="{h + 22}" width="10" height="8" fill="{ACCENT}"/><text x="{left + 94}" y="{h + 30}" font-size="10" fill="{MUTED}">Agency</text></svg>')
    return "".join(parts)


def margin_bars(pkgs: list[Package]) -> str:
    row, left, w = 16, 84, 520
    span = max(abs(p.margin_pct) for p in pkgs)
    zero = left + (w - left) * (span / (2 * span))
    scale = (w - left) / (2 * span)
    h = len(pkgs) * row + 10
    parts = [f'<svg viewBox="0 0 {w} {h}" width="100%" role="img" aria-label="Margin by resident">',
             f'<line x1="{zero}" x2="{zero}" y1="0" y2="{h}" stroke="{GREY}" stroke-dasharray="2 3"/>']
    for i, p in enumerate(pkgs):
        y = i * row + 4
        v = p.margin_pct
        x = zero if v >= 0 else zero + v * scale
        col = ACCENT if v < 0 else "#d1d5db"
        r = p.resident
        parts.append(f'<text x="0" y="{y + 10}" font-size="11" fill="{MUTED}">Rm {r.room} · {"LA" if r.funding == "local_authority" else "CHC" if r.funding == "nhs_chc" else "Pvt"}</text>')
        parts.append(f'<rect x="{x}" y="{y}" width="{abs(v) * scale}" height="{row - 6}" rx="3" fill="{col}"><title>{escape(f"Room {r.room}: fee {gbp(r.weekly_fee)}, cost {gbp(p.cost)}, margin {v:.0%}")}</title></rect>')
    parts.append("</svg>")
    return "".join(parts)


def render(home: str, residents: list[Resident], settings: Settings, cov: list[ShiftCoverage], pay: PayrollSummary,
           pkgs: list[Package], findings: list[Finding]) -> str:
    days = sorted({c.day for c in cov})
    period = f"{days[0]:%d %b} to {days[-1]:%d %b %Y}"
    weekly_rev = sum(r.weekly_fee for r in residents)
    weekly_staff = pay.total_cost / pay.weeks
    total_value = sum(f.yearly_value for f in findings)
    losing = [p for p in pkgs if p.margin < 0]

    table = "".join(
        f"<tr><td>{escape(p.resident.room)}</td><td>{p.resident.funding.replace('_', ' ').title()}</td><td>{p.resident.dependency.replace('_', ' ')}</td>"
        f"<td class=r>{p.resident.care_hours_per_week:.0f}h</td><td class=r>{gbp(p.resident.weekly_fee)}</td><td class=r>{gbp(p.cost)}</td>"
        f"<td class='r {'neg' if p.margin < 0 else ''}'>{gbp(p.margin)}</td><td class=r>{gbp(p.fee_for_margin(settings.target_margin))}</td></tr>"
        for p in pkgs[:10]
    )
    cards = "".join(
        f"<div class=f><div class=ft>{escape(f.title)}</div><div class=fd>{escape(f.detail)}</div>"
        f"{f'<div class=fv>~{gbp(f.yearly_value)} a year</div>' if f.yearly_value else ''}</div>"
        for f in findings
    )

    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(home)} · rota and profitability</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;font:15px/1.5 Inter,system-ui,-apple-system,sans-serif;color:{INK};background:#fff}}
.wrap{{max-width:1040px;margin:0 auto;padding:40px 24px 60px}}h1{{font-size:26px;margin:0}}.sub{{color:{MUTED};margin:2px 0 26px}}
h2{{font-size:17px;margin:36px 0 6px}}p.lead{{color:{MUTED};margin:0 0 14px;font-size:14px}}
.kpis{{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}}.k{{border:1px solid {LINE};border-radius:14px;padding:16px}}
.k span{{color:{MUTED};font-size:13px}}.k b{{display:block;font-size:24px;margin-top:2px}}.k.a b{{color:{ACCENT}}}
.hero{{border:1px solid {LINE};border-radius:18px;padding:22px 24px;margin:22px 0 4px;display:flex;justify-content:space-between;align-items:center;gap:20px}}
.hero b{{font-size:30px;color:{ACCENT}}}.hero span{{color:{MUTED};font-size:14px;max-width:560px}}
.fs{{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:12px}}.f{{border:1px solid {LINE};border-radius:14px;padding:16px}}
.ft{{font-weight:600}}.fd{{color:{MUTED};font-size:14px;margin-top:4px}}.fv{{margin-top:10px;font-weight:600;color:{ACCENT}}}
.two{{display:grid;grid-template-columns:1fr 1fr;gap:24px}}.panel{{border:1px solid {LINE};border-radius:16px;padding:18px}}
table{{width:100%;border-collapse:collapse;font-size:13px}}th,td{{padding:8px 6px;border-bottom:1px solid {LINE};text-align:left}}th{{color:{MUTED};font-weight:500}}
.r{{text-align:right}}.neg{{color:{ACCENT};font-weight:600}}.note{{color:{MUTED};font-size:12px;margin-top:28px}}
</style></head><body><div class=wrap>
<h1>{escape(home)}</h1><p class=sub>Rota, payroll and package profitability · {period} · {len(residents)} of {settings.beds} beds filled</p>
<div class=kpis>
<div class=k><span>Weekly fee income</span><b>{gbp(weekly_rev)}</b></div>
<div class=k><span>Weekly staff cost</span><b>{gbp(weekly_staff)}</b></div>
<div class=k><span>Staff cost vs income</span><b>{weekly_staff / weekly_rev:.0%}</b></div>
<div class="k a"><span>Packages losing money</span><b>{len(losing)} of {len(pkgs)}</b></div>
</div>
<div class=hero><span>Up to this much a year is being left on the table, based on {pay.weeks:.0f} weeks of rota data. Some findings overlap, so treat it as the ceiling.</span><b>{gbp(total_value)}</b></div>
<h2>What we found</h2><div class=fs>{cards}</div>
<h2>Rota cover, shift by shift</h2><p class=lead>Each square is one shift. Hover for headcount and hours.</p>
<div class=panel>{rota_strip(cov)}</div>
<div class=two>
<div><h2>Staff cost by week</h2><p class=lead>Agency in orange.</p><div class=panel>{weekly_bars(pay)}</div></div>
<div><h2>Margin by resident</h2><p class=lead>Each bar is one resident's weekly margin after care and overheads.</p><div class=panel>{margin_bars(pkgs)}</div></div>
</div>
<h2>Packages to review first</h2><p class=lead>Lowest margin first. Last column is the weekly fee needed for a {settings.target_margin:.0%} margin.</p>
<table><tr><th>Room</th><th>Funding</th><th>Needs</th><th class=r>Care / wk</th><th class=r>Fee</th><th class=r>Cost</th><th class=r>Margin</th><th class=r>Fee for {settings.target_margin:.0%}</th></tr>{table}</table>
<p class=note>Care cost uses the home's real rota mix (agency included) with {settings.on_cost_rate:.0%} on-costs, plus {gbp(settings.overhead_per_bed_week)} per bed per week for food, utilities and running costs. Staffing need comes from residents' assessed care hours, not a fixed ratio. Built by Samuel Ayo, aystoai.com</p>
</div></body></html>"""
