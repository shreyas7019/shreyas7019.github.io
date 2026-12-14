"""Airline safety kit: raw CSV -> star schema CSVs -> stats.json -> preview PNGs.

Run from the project folder:  python3 src/pipeline.py
"""
import json
import urllib.request
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data/raw/airline-safety.csv"
OUT = ROOT / "data/processed"
IMG = ROOT / "images"
URL = "https://raw.githubusercontent.com/fivethirtyeight/data/master/airline-safety/airline-safety.csv"

NAVY, AMBER, PAPER, INK, MUTED, GRID = "#13294b", "#f2b632", "#f6f4ef", "#0f1b2d", "#4a586b", "#ddd8cc"
plt.rcParams.update({
    "figure.facecolor": PAPER, "axes.facecolor": PAPER, "savefig.facecolor": PAPER,
    "axes.edgecolor": GRID, "axes.labelcolor": INK, "xtick.color": MUTED, "ytick.color": MUTED,
    "axes.spines.top": False, "axes.spines.right": False, "font.size": 11,
    "axes.titleweight": "bold", "axes.titlesize": 14, "axes.titlecolor": INK,
})

PERIODS = [  # key, label, raw column suffix, start, end
    (1, "1985-1999", "85_99", 1985, 1999),
    (2, "2000-2014", "00_14", 2000, 2014),
]
PER = 1e12  # rates are per trillion available seat km (ASK)


def load():
    if not RAW.exists():
        RAW.parent.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(URL, RAW)
    raw = pd.read_csv(RAW)
    assert len(raw) == 56 and raw["airline"].is_unique, "unexpected source shape"
    return raw


def star_schema(raw):
    dim_airline = pd.DataFrame({
        "AirlineKey": range(1, len(raw) + 1),
        "Airline": raw["airline"].str.rstrip("*"),
        "IncludesRegionalSubsidiaries": raw["airline"].str.endswith("*"),
        "AvailSeatKmPerWeek": raw["avail_seat_km_per_week"],
    })
    dim_period = pd.DataFrame(
        [(k, lbl, s, e, e - s + 1) for k, lbl, _, s, e in PERIODS],
        columns=["PeriodKey", "Period", "StartYear", "EndYear", "Years"])
    rows = []
    for k, _, suf, s, e in PERIODS:
        rows.append(pd.DataFrame({
            "AirlineKey": dim_airline["AirlineKey"], "PeriodKey": k,
            "Incidents": raw[f"incidents_{suf}"],
            "FatalAccidents": raw[f"fatal_accidents_{suf}"],
            "Fatalities": raw[f"fatalities_{suf}"],
            # shortcut: assumes 2014-era weekly capacity held for all 15 years (same simplification as the source story)
            "ExposureASK": raw["avail_seat_km_per_week"] * 52 * (e - s + 1),
        }))
    fact = pd.concat(rows, ignore_index=True)
    return dim_airline, dim_period, fact


def analyse(dim_airline, fact):
    f = fact.merge(dim_airline[["AirlineKey", "Airline"]])
    for m in ["Incidents", "FatalAccidents", "Fatalities"]:
        f[f"{m}Rate"] = f[m] / f["ExposureASK"] * PER
    wide = f.pivot(index="Airline", columns="PeriodKey")
    by_p = fact.groupby("PeriodKey").sum(numeric_only=True)
    s = {"airlines": int(len(dim_airline))}
    for k, lbl, *_ in PERIODS:
        p = by_p.loc[k]
        s[lbl] = {
            "incidents": int(p.Incidents), "fatal_accidents": int(p.FatalAccidents),
            "fatalities": int(p.Fatalities),
            "incident_rate": round(p.Incidents / p.ExposureASK * PER, 2),
            "fatal_accident_rate": round(p.FatalAccidents / p.ExposureASK * PER, 3),
            "airlines_zero_fatal": int((fact[fact.PeriodKey == k].FatalAccidents == 0).sum()),
        }
    a, b = s["1985-1999"], s["2000-2014"]
    s["incident_rate_change_pct"] = round((b["incident_rate"] / a["incident_rate"] - 1) * 100, 1)
    s["fatal_accident_rate_change_pct"] = round((b["fatal_accident_rate"] / a["fatal_accident_rate"] - 1) * 100, 1)
    s["airlines_lower_incident_rate"] = int((wide["IncidentsRate"][2] < wide["IncidentsRate"][1]).sum())
    s["rate_correlation_r"] = {m: round(wide[f"{m}Rate"][1].corr(wide[f"{m}Rate"][2]), 2)
                               for m in ["Incidents", "FatalAccidents", "Fatalities"]}
    return f, wide, s


def kpi(ax, x, y, value, label, w=0.30, h=0.24):
    ax.add_patch(plt.Rectangle((x, y), w, h, transform=ax.transAxes, color="white", ec=GRID))
    ax.add_patch(plt.Rectangle((x, y), 0.008, h, transform=ax.transAxes, color=AMBER))
    ax.text(x + 0.03, y + h * 0.58, value, transform=ax.transAxes, fontsize=26, weight="bold", color=NAVY)
    ax.text(x + 0.03, y + h * 0.2, label, transform=ax.transAxes, fontsize=10.5, color=MUTED)


def period_bars(ax, s, key, title, fmt):
    vals = [s[l][key] for _, l, *_ in PERIODS]
    labels = [l for _, l, *_ in PERIODS]
    bars = ax.bar(labels, vals, color=[NAVY, AMBER], width=0.55)
    ax.bar_label(bars, labels=[fmt.format(v) for v in vals], padding=3, color=INK, weight="bold")
    ax.set_title(title, loc="left")
    ax.set_yticks([]); ax.spines["left"].set_visible(False)
    ax.set_ylim(0, max(vals) * 1.2)


def cover(s):
    fig = plt.figure(figsize=(12, 6.75), dpi=100)
    fig.text(0.05, 0.9, "Airline Safety & Reliability Dashboard", fontsize=26, weight="bold", color=NAVY, family="serif")
    fig.text(0.05, 0.85, f"{s['airlines']} airlines, 1985-1999 vs 2000-2014  |  Preview rendered in Python",
             fontsize=12, color=MUTED)
    top = fig.add_axes([0.05, 0.56, 0.9, 0.25]); top.axis("off")
    kpi(top, 0.00, 0.05, f"{s['incident_rate_change_pct']:+.0f}%", "Incident rate per trillion ASK", w=0.31, h=0.9)
    kpi(top, 0.345, 0.05, f"{s['fatal_accident_rate_change_pct']:+.0f}%", "Fatal-accident rate per trillion ASK", w=0.31, h=0.9)
    kpi(top, 0.69, 0.05, f"{s['airlines_lower_incident_rate']}/{s['airlines']}", "Airlines with a lower incident rate", w=0.31, h=0.9)
    for i, (key, t, fmt) in enumerate([("incident_rate", "Incidents / trillion ASK", "{:.1f}"),
                                       ("fatal_accident_rate", "Fatal accidents / trillion ASK", "{:.2f}"),
                                       ("fatalities", "Fatalities", "{:,}")]):
        period_bars(fig.add_axes([0.05 + i * 0.32, 0.08, 0.26, 0.38]), s, key, t, fmt)
    fig.savefig(IMG / "cover.png", dpi=100); plt.close(fig)


def dumbbell(wide):
    r = wide["IncidentsRate"].sort_values(2)
    fig, ax = plt.subplots(figsize=(10, 14), dpi=100)
    y = range(len(r))
    ax.hlines(y, r[1], r[2], color=GRID, lw=2)
    ax.scatter(r[1], y, color=NAVY, s=28, label="1985-1999", zorder=3)
    ax.scatter(r[2], y, color=AMBER, s=34, label="2000-2014", zorder=3, ec=NAVY, lw=0.5)
    ax.set_yticks(list(y), r.index, fontsize=9)
    ax.set_xlim(left=0)
    ax.set_xlabel("Incidents per trillion available seat km")
    ax.set_title("Incident rate by airline, earlier vs later period", loc="left")
    ax.legend(loc="lower right", frameon=False)
    ax.grid(axis="x", color=GRID, lw=0.6)
    fig.text(0.01, 0.005, "Preview rendered in Python. Source: FiveThirtyEight / Aviation Safety Network.", fontsize=9, color=MUTED)
    fig.tight_layout(rect=(0, 0.01, 1, 1)); fig.savefig(IMG / "incident_rate_by_airline.png"); plt.close(fig)


def scatter(wide, s):
    fig, axes = plt.subplots(1, 3, figsize=(13, 4.6), dpi=100)
    for ax, (m, t) in zip(axes, [("Incidents", "Incidents"), ("FatalAccidents", "Fatal accidents"), ("Fatalities", "Fatalities")]):
        ax.scatter(wide[f"{m}Rate"][1], wide[f"{m}Rate"][2], color=NAVY, alpha=0.75, s=26)
        ax.set_title(f"{t}  (r = {s['rate_correlation_r'][m]:.2f})", loc="left", fontsize=12)
        ax.set_xlabel("Rate 1985-1999"); ax.grid(color=GRID, lw=0.6)
    axes[0].set_ylabel("Rate 2000-2014")
    fig.suptitle("Does an airline's past rate predict its later rate? (per trillion ASK)", x=0.01, ha="left",
                 weight="bold", color=INK, fontsize=14)
    fig.text(0.01, 0.01, "Preview rendered in Python. r = Pearson correlation across 56 airlines.", fontsize=9, color=MUTED)
    fig.tight_layout(rect=(0, 0.04, 1, 0.95)); fig.savefig(IMG / "past_vs_present.png"); plt.close(fig)


def schema_diagram():
    fig, ax = plt.subplots(figsize=(11, 5), dpi=100); ax.axis("off"); ax.set_xlim(0, 11); ax.set_ylim(0, 5)
    boxes = {
        "DimAirline": (0.3, 1.2, ["AirlineKey (PK)", "Airline", "IncludesRegionalSubsidiaries", "AvailSeatKmPerWeek"], GRID),
        "FactSafety": (4.0, 0.9, ["AirlineKey (FK)", "PeriodKey (FK)", "Incidents", "FatalAccidents", "Fatalities", "ExposureASK"], AMBER),
        "DimPeriod": (7.7, 1.2, ["PeriodKey (PK)", "Period", "StartYear", "EndYear", "Years"], GRID),
    }
    for name, (x, y, cols, edge) in boxes.items():
        h = 0.45 * len(cols) + 0.7
        ax.add_patch(plt.Rectangle((x, y), 3, h, color="white", ec=edge, lw=2))
        ax.add_patch(plt.Rectangle((x, y + h - 0.55), 3, 0.55, color=NAVY))
        ax.text(x + 0.15, y + h - 0.37, name, color="white", weight="bold", fontsize=12)
        for i, c in enumerate(cols):
            ax.text(x + 0.15, y + h - 0.95 - i * 0.45, c, fontsize=10.5, color=INK)
    for x0, x1 in [(3.3, 4.0), (7.7, 7.0)]:
        ax.annotate("", (x1, 2.6), (x0, 2.6), arrowprops=dict(arrowstyle="-", color=NAVY, lw=1.6))
    ax.text(3.65, 2.75, "1 : *", ha="center", fontsize=10, color=MUTED)
    ax.text(7.35, 2.75, "* : 1", ha="center", fontsize=10, color=MUTED)
    ax.set_title("Star schema used by the Power BI model", loc="left")
    fig.savefig(IMG / "star_schema.png", bbox_inches="tight"); plt.close(fig)


def main():
    raw = load()
    dim_airline, dim_period, fact = star_schema(raw)
    OUT.mkdir(parents=True, exist_ok=True); IMG.mkdir(exist_ok=True)
    dim_airline.to_csv(OUT / "DimAirline.csv", index=False)
    dim_period.to_csv(OUT / "DimPeriod.csv", index=False)
    fact.to_csv(OUT / "FactSafety.csv", index=False)
    f, wide, s = analyse(dim_airline, fact)
    # self-check: the unpivoted fact must add back up to the raw totals
    assert fact.Incidents.sum() == raw.incidents_85_99.sum() + raw.incidents_00_14.sum()
    assert fact.Fatalities.sum() == raw.fatalities_85_99.sum() + raw.fatalities_00_14.sum()
    (OUT / "stats.json").write_text(json.dumps(s, indent=2))
    cover(s); dumbbell(wide); scatter(wide, s); schema_diagram()
    print(json.dumps(s, indent=2))


if __name__ == "__main__":
    main()
