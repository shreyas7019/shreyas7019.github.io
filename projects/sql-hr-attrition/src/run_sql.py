"""Load the IBM HR attrition CSV into SQLite, run every src/sql/*.sql file,
save each named query to data/processed/<name>.csv, and render the charts.

Usage (from the project folder):  python3 src/run_sql.py
"""
import re
import sqlite3
import urllib.request
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw" / "emp_attrition.csv"
OUT = ROOT / "data" / "processed"
IMG = ROOT / "images"
DB = ROOT / "data" / "hr_attrition.sqlite"
URL = ("https://raw.githubusercontent.com/IBM/employee-attrition-aif360/"
       "master/data/emp_attrition.csv")

NAVY, AMBER, PAPER, INK, MUTED, GRID = "#13294b", "#f2b632", "#f6f4ef", "#0f1b2d", "#4a586b", "#ddd8cc"
plt.rcParams.update({
    "figure.facecolor": PAPER, "axes.facecolor": PAPER, "savefig.facecolor": PAPER,
    "font.family": "DejaVu Sans", "font.size": 12, "axes.edgecolor": GRID,
    "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": INK,
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.titlesize": 16, "axes.titleweight": "bold", "axes.titlecolor": INK,
    "axes.titlelocation": "left",
})


def split_queries(sql_text):
    """Return [(name, sql)] for each '-- name: x' block in a .sql file."""
    parts = re.split(r"^-- name:\s*(\w+)\s*$", sql_text, flags=re.M)
    return [(parts[i], parts[i + 1].strip()) for i in range(1, len(parts), 2)]


assert split_queries("-- c\n-- name: a\nSELECT 1;\n-- name: b\nSELECT 2;") == [
    ("a", "SELECT 1;"), ("b", "SELECT 2;")]


def load_db():
    if not RAW.exists():
        RAW.parent.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(URL, RAW)
    df = pd.read_csv(RAW, encoding="utf-8-sig")  # file starts with a BOM
    DB.unlink(missing_ok=True)
    con = sqlite3.connect(DB)
    df.to_sql("employees", con, index=False)
    return con


def run_all(con):
    OUT.mkdir(parents=True, exist_ok=True)
    results = {}
    for path in sorted((ROOT / "src" / "sql").glob("*.sql")):
        for name, sql in split_queries(path.read_text()):
            results[name] = pd.read_sql_query(sql, con)
            results[name].to_csv(OUT / f"{name}.csv", index=False)
            print(f"{path.name:28s} -> {name}.csv ({len(results[name])} rows)")
    return results


def save(fig, name):
    fig.savefig(IMG / name, dpi=100)
    plt.close(fig)


def hbar(ax, labels, values, overall, highlight):
    """Horizontal bars, navy by default, amber for highlighted rows, value labels."""
    colors = [AMBER if h else NAVY for h in highlight]
    ax.barh(labels, values, color=colors, height=0.68, edgecolor=PAPER, linewidth=2)
    for y, v in enumerate(values):
        ax.text(v + 0.6, y, f"{v:.1f}%", va="center", color=INK, fontsize=11)
    ax.axvline(overall, color=MUTED, ls="--", lw=1.2)
    ax.xaxis.grid(True, color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.set_xlim(0, max(values) * 1.18)
    ax.set_xlabel("Attrition rate (%)")


def charts(r):
    IMG.mkdir(exist_ok=True)
    overall = float(r["overall_rate"].attrition_pct[0])
    seg = r["segment_rates"]

    # 1. Selected segment cuts as small multiples, same x scale.
    dims = ["Overtime", "Marital status", "Job level", "Business travel",
            "Age band", "Stock option level"]
    fig, axes = plt.subplots(2, 3, figsize=(13, 7.2), sharex=True)
    xmax = seg[seg.dimension.isin(dims)].attrition_pct.max() * 1.25
    for ax, d in zip(axes.flat, dims):
        s = seg[seg.dimension == d].sort_values("segment", ascending=False)
        hbar(ax, s.segment, s.attrition_pct.tolist(), overall,
             (s.attrition_pct == s.attrition_pct.max()).tolist())
        ax.set_xlim(0, xmax)
        ax.set_title(d, fontsize=13)
        ax.set_xlabel("")
    fig.suptitle(f"Attrition rate by segment (dashed line = company rate, {overall:.1f}%)",
                 x=0.01, ha="left", fontsize=16, fontweight="bold", color=INK)
    fig.supxlabel("Attrition rate (%)", color=MUTED, fontsize=12)
    fig.tight_layout()
    save(fig, "segment_rates.png")

    # 2. Job role ranking (window RANK / share of leavers).
    rr = r["role_ranking"].sort_values("attrition_pct")
    fig, ax = plt.subplots(figsize=(11, 6.2))
    hbar(ax, rr.JobRole, rr.attrition_pct.tolist(), overall,
         (rr.attrition_pct > overall).tolist())
    ax.set_title("Attrition rate by job role")
    ax.text(0, -0.13, "Amber = above the company rate (dashed line). Source: IBM HR Analytics "
            "Employee Attrition dataset.", transform=ax.transAxes, color=MUTED, fontsize=10)
    fig.tight_layout()
    save(fig, "role_ranking.png")

    # 3. Pay quartile within job level (NTILE partitioned by level).
    pq = r["pay_quartile_within_level"]
    fig, ax = plt.subplots(figsize=(10, 5.6))
    colors = [AMBER if q == "Q4" else NAVY for q in pq.pay_quartile_within_level]
    ax.bar(pq.pay_quartile_within_level, pq.attrition_pct, color=colors, width=0.6,
           edgecolor=PAPER, linewidth=2)
    for x, v in enumerate(pq.attrition_pct):
        ax.text(x, v + 0.4, f"{v:.1f}%", ha="center", color=INK, fontsize=12)
    ax.axhline(overall, color=MUTED, ls="--", lw=1.2)
    ax.set_ylim(0, pq.attrition_pct.max() * 1.15)
    ax.set_ylabel("Attrition rate (%)")
    ax.set_xlabel("Monthly-income quartile among peers at the same job level (Q1 = lowest paid)")
    ax.yaxis.grid(True, color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.set_title("Best-paid quarter of each job level leaves least often")
    fig.tight_layout()
    save(fig, "pay_quartile_within_level.png")

    # 4. Cumulative share of leavers by tenure (running SUM window).
    tc = r["tenure_cumulative"]
    fig, ax = plt.subplots(figsize=(10, 5.6))
    ax.plot(tc.YearsAtCompany, tc.cumulative_share_pct, color=NAVY, lw=2.5,
            marker="o", ms=5)
    for yrs in (1, 5):
        v = float(tc.loc[tc.YearsAtCompany == yrs, "cumulative_share_pct"].iloc[0])
        ax.plot(yrs, v, "o", color=AMBER, ms=11, mec=NAVY, mew=1.5, zorder=3)
        ax.annotate(f"{v:.0f}% of leavers had\n{yrs} or fewer years' tenure", (yrs, v),
                    xytext=(yrs + 3, v - 18), color=INK, fontsize=11,
                    arrowprops=dict(arrowstyle="-", color=MUTED))
    ax.set_ylim(0, 105)
    ax.set_xlabel("Years at company (at time of snapshot)")
    ax.set_ylabel("Cumulative share of all leavers (%)")
    ax.grid(True, color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.set_title("Most leavers are early in their tenure")
    fig.tight_layout()
    save(fig, "tenure_cumulative.png")

    # 5. Risk flag count (CTE chain) - also used for the cover.
    rf = r["risk_flag_rates"]
    def flag_chart(ax, fontsize):
        colors = [AMBER if n >= 4 else NAVY for n in rf.flag_count]
        ax.bar(rf.flag_count.astype(str), rf.attrition_pct, color=colors, width=0.66,
               edgecolor=PAPER, linewidth=2)
        for x, (v, n) in enumerate(zip(rf.attrition_pct, rf.headcount)):
            ax.text(x, max(v, overall + 2) + 1, f"{v:.0f}%\nn={n}", ha="center", color=INK, fontsize=fontsize)
        ax.axhline(overall, color=MUTED, ls="--", lw=1.2)
        ax.set_ylim(0, rf.attrition_pct.max() * 1.22)
        ax.set_xlabel("Number of risk flags an employee has (of 6)")
        ax.set_ylabel("Attrition rate (%)")
        ax.yaxis.grid(True, color=GRID, lw=0.8)
        ax.set_axisbelow(True)

    fig, ax = plt.subplots(figsize=(10, 5.8))
    flag_chart(ax, 11)
    ax.set_title("Attrition climbs with each stacked risk flag")
    ax.text(0, -0.2, "Flags: overtime, single, job level 1, pay below role median, "
            "low job/environment satisfaction, no stock options.",
            transform=ax.transAxes, color=MUTED, fontsize=10)
    fig.tight_layout()
    save(fig, "risk_flags.png")

    # Cover 1200x675.
    fig = plt.figure(figsize=(12, 6.75))
    fig.text(0.05, 0.9, "SQL · HR ATTRITION", color="#b07d12", fontsize=14, fontweight="bold")
    fig.text(0.05, 0.8, "Who leaves, and which risk flags pile up", color=NAVY,
             fontsize=28, fontweight="bold", family="DejaVu Serif")
    fig.text(0.05, 0.73, f"IBM HR Analytics Employee Attrition dataset, {int(r['overall_rate'].headcount[0]):,} "
             f"employees, {overall:.1f}% attrition (dashed line). SQLite + Python.", color=MUTED, fontsize=13)
    ax = fig.add_axes([0.08, 0.13, 0.88, 0.52])
    flag_chart(ax, 12)
    fig.savefig(IMG / "cover.png", dpi=100)
    plt.close(fig)


if __name__ == "__main__":
    con = load_db()
    results = run_all(con)
    # Sanity checks tying the SQL outputs together.
    ov = results["overall_rate"]
    assert results["dq_overview"].row_count[0] == ov.headcount[0]
    assert results["risk_flag_rates"].headcount.sum() == ov.headcount[0]
    assert results["tenure_cumulative"].cumulative_share_pct.iloc[-1] == 100.0
    charts(results)
    print("charts written to", IMG)
