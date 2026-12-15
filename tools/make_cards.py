#!/usr/bin/env python3
"""Draw the homepage card for each case study (projects/<slug>/images/card.png, 1200x750): one two-bar
comparison from the project's data/processed files, no title band, text large enough to read at phone width.
Run: python3 tools/make_cards.py && python3 tools/optimize_images.py   (needs Pillow)
"""
import csv
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
PR = ROOT / "projects"
WHITE, INK, MUTED, RULE, ACCENT = "#fbf9f4", "#16202f", "#4f5560", "#cfc7b6", "#9b2c1c"
SERIF = ROOT / "assets" / "libre-caslon-text.ttf"
SANS = ROOT / "assets" / "fonts" / "public-sans-var.woff2"
MINUS = "−"


def font(path, size, weight=None):
    f = ImageFont.truetype(str(path), size)
    if weight:
        f.set_variation_by_axes([weight])
    return f


def rows(path):
    with open(path, newline="") as fh:
        return list(csv.DictReader(fh))


def card(slug, unit, bars, note):
    """bars: [(label, value, shown text)], first = earlier/baseline (muted), second = highlight (accent)."""
    W, H, M = 1200, 750, 72
    im = Image.new("RGB", (W, H), WHITE)
    d = ImageDraw.Draw(im)
    lab, num, small = font(SANS, 46, 500), font(SERIF, 84), font(SANS, 44, 600)
    d.text((M, 64), unit, font=small, fill=INK)
    d.rectangle([M, 136, W - M, 137], fill=INK)
    top = max(v for _, v, _ in bars)
    span = W - 2 * M - 300  # room right of the longest bar for its value
    for i, (label, v, text) in enumerate(bars):
        y = 184 + i * 220
        d.text((M, y), label, font=lab, fill=MUTED)
        w = max(8, round(span * v / top))
        d.rectangle([M, y + 70, M + w, y + 170], fill=ACCENT if i else RULE)
        d.text((M + w + 24, y + 120), text, font=num, fill=INK, anchor="lm")
    d.rectangle([M, 640, W - M, 640], fill=RULE)
    d.text((M, 660), note, font=lab, fill=ACCENT)
    out = PR / slug / "images" / "card.png"
    im.save(out, optimize=True)
    assert Image.open(out).size == (W, H)


def main():
    s = json.loads((PR / "powerbi-airline-safety/data/processed/stats.json").read_text())
    a, b = s["1985-1999"]["fatal_accident_rate"], s["2000-2014"]["fatal_accident_rate"]
    card("powerbi-airline-safety", "Fatal accidents per trillion seat-km",
         [("1985–1999", a, f"{a:.2f}"), ("2000–2014", b, f"{b:.2f}")],
         f"{MINUS}{abs(s['fatal_accident_rate_change_pct']):.1f}% across 56 airlines")

    co2 = {r["Year"]: float(r["Total CO2 (Mt)"]) for r in rows(PR / "powerbi-energy-emissions/data/processed/kpi_by_year.csv")}
    card("powerbi-energy-emissions", "Fossil and industry CO2, Mt",
         [("2000", co2["2000"], f"{co2['2000']:,.0f}"), ("2024", co2["2024"], f"{co2['2024']:,.0f}")],
         f"+{co2['2024'] / co2['2000'] - 1:.1%} since 2000")

    k = json.loads((PR / "power-automate-report-workflow/data/processed/summary.json").read_text())["kpis"]
    card("power-automate-report-workflow", "Weekly report, one run",
         [("Orders in the report", k["orders"], f"{k['orders']}"),
          ("Exceptions routed for approval", k["exceptions"], f"{k['exceptions']}")],
         f"{k['on_time_pct']:.1f}% of shipped orders on time")

    m = {r["method"]: float(r["MAE"]) for r in rows(PR / "python-demand-forecasting/data/processed/metrics.csv")}
    base, best = m["Baseline: same hour last week"], m["GBM: calendar + lags + weather"]
    card("python-demand-forecasting", "Forecast error, rentals per hour (MAE)",
         [("Same hour last week", base, f"{base:.1f}"), ("Gradient boosting", best, f"{best:.1f}")],
         f"{MINUS}{1 - best / base:.0%} error, Sep–Dec 2012")

    ot = {r[list(r)[1]]: float(r[list(r)[-1]]) for r in rows(PR / "sql-hr-attrition/data/processed/segment_rates.csv")
          if r[list(r)[0]] == "Overtime"}
    card("sql-hr-attrition", "Attrition rate, 1,470 employees",
         [("No overtime", ot["No"], f"{ot['No']:.1f}%"), ("Overtime", ot["Yes"], f"{ot['Yes']:.1f}%")],
         "Overtime is the clearest signal")
    print("wrote 5 card.png files")


if __name__ == "__main__":
    main()
