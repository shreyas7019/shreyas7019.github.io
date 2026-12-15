#!/usr/bin/env python3
"""Draw the social card (assets/og.png, 1200x630) and the apple-touch-icon (assets/apple-touch-icon.png, 180x180)
in the site palette, plus one card per case study (assets/og-<slug>.png). Names and titles only, no metrics.  Run: python3 tools/make_og.py   (needs Pillow)
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
A = ROOT / "assets"
PAPER, PAPER2, INK, MUTED, RULE, ACCENT = "#f3efe6", "#ebe5d8", "#16202f", "#4f5560", "#cfc7b6", "#9b2c1c"
SERIF = A / "libre-caslon-text.ttf"
SANS = A / "fonts" / "public-sans-var.woff2"


def font(path, size, weight=None):
    f = ImageFont.truetype(str(path), size)
    if weight:
        f.set_variation_by_axes([weight])
    return f


def double_rule(d, x0, x1, y):
    d.rectangle([x0, y, x1, y + 1], fill=INK)
    d.rectangle([x0, y + 4, x1, y + 5], fill=INK)


def og():
    W, H, M = 1200, 630, 80
    im = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(im)
    kick = font(SANS, 22, 600)
    d.text((M, 70), "PORTFOLIO", font=kick, fill=MUTED)
    double_rule(d, M, W - M, 112)
    # same flat "control chart" motif as the homepage hero: readings around a centre line, no values
    xs = range(760, 1110, 35)
    ys = [250, 226, 262, 238, 214, 246, 270, 232, 244, 222]
    d.line([(760, 240), (1110, 240)], fill=INK, width=2)
    for y in (196, 284):
        for x in range(760, 1110, 14):
            d.line([(x, y), (x + 7, y)], fill=RULE, width=2)
    d.line(list(zip(xs, ys)), fill=MUTED, width=2, joint="curve")
    for i, (x, y) in enumerate(zip(xs, ys)):
        r = 6 if i == len(ys) - 1 else 4
        d.ellipse([x - r, y - r, x + r, y + r], fill=ACCENT if i == len(ys) - 1 else INK)
    name = font(SERIF, 104)
    d.text((M - 4, 296), "Shreyas", font=name, fill=INK)
    d.text((M - 4, 404), "Adyanthaya", font=name, fill=INK)
    d.rectangle([M, 574, M + 48, 575], fill=INK)
    d.text((M + 64, 560), "Data & Business Intelligence Analyst", font=font(SANS, 26, 500), fill=INK)
    d.text((W - M, 560), "shreyas7019.github.io", font=font(SANS, 22, 500), fill=ACCENT, anchor="ra")
    im.save(A / "og.png", optimize=True)
    return im


CASES = [("powerbi-airline-safety", "01", "Power BI", "Airline Safety & Reliability Dashboard"),
         ("powerbi-energy-emissions", "02", "Power BI", "Global Energy & CO2 Executive Dashboard"),
         ("power-automate-report-workflow", "03", "Power Automate", "Automated KPI Report & Exception Approvals"),
         ("python-demand-forecasting", "04", "Python", "Forecasting Hourly Bike-Rental Demand"),
         ("sql-hr-attrition", "05", "SQL", "Employee Attrition in SQL")]


def case_og(slug, no, kind, title):
    W, H, M = 1200, 630, 80
    im = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(im)
    d.text((M, 70), f"CASE STUDY {no}  ·  {kind.upper()}", font=font(SANS, 22, 600), fill=ACCENT)
    double_rule(d, M, W - M, 112)
    big = font(SERIF, 76)
    lines, cur = [], ""
    for w in title.split():  # greedy wrap to the text width
        t = f"{cur} {w}".strip()
        if d.textlength(t, font=big) > W - 2 * M and cur:
            lines.append(cur); cur = w
        else:
            cur = t
    lines.append(cur)
    assert len(lines) <= 3, title
    for i, line in enumerate(lines):
        d.text((M - 3, 160 + i * 92), line, font=big, fill=INK)
    d.rectangle([M, 574, M + 48, 575], fill=INK)
    d.text((M + 64, 560), "Shreyas Adyanthaya", font=font(SANS, 26, 500), fill=INK)
    d.text((W - M, 560), "shreyas7019.github.io", font=font(SANS, 22, 500), fill=ACCENT, anchor="ra")
    im.save(A / f"og-{slug}.png", optimize=True)
    return im


def touch_icon():
    S = 180
    im = Image.new("RGB", (S, S), INK)
    d = ImageDraw.Draw(im)
    d.text((S / 2, 124), "S", font=font(SERIF, 108), fill=PAPER, anchor="ms")
    d.rectangle([34, 146, 146, 153], fill="#c4503a")
    im.save(A / "apple-touch-icon.png", optimize=True)
    return im


if __name__ == "__main__":
    assert og().size == (1200, 630)
    assert touch_icon().size == (180, 180)
    assert all(case_og(*c).size == (1200, 630) for c in CASES)
    print("wrote assets/og.png, assets/og-<slug>.png x5 and assets/apple-touch-icon.png")
