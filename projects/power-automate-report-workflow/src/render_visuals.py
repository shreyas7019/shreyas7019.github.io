"""Render all PNGs in images/ from the flow JSON and the simulator output.

Flow diagrams are drawn by parsing src/flows/*.json (runAfter graph + nested If/Foreach),
so the picture always matches the definition. Charts and the email mock-up read
data/processed/*, produced by kpi_sim.py from SYNTHETIC sample data.
"""
import csv
import json
import textwrap
from collections import Counter
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

ROOT = Path(__file__).resolve().parents[1]
IMG = ROOT / "images"
PROC = ROOT / "data" / "processed"
NAVY, AMBER, PAPER, INK, MUTED, LINE = "#13294b", "#f2b632", "#f6f4ef", "#0f1b2d", "#4a586b", "#ddd8cc"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11, "axes.edgecolor": MUTED,
                     "axes.labelcolor": INK, "xtick.color": MUTED, "ytick.color": MUTED,
                     "figure.facecolor": PAPER, "axes.facecolor": PAPER, "savefig.facecolor": PAPER})

# ---------- flow diagrams ----------
LW, LH, GX, GY, PAD, HEAD = 3.9, 0.95, 0.45, 0.75, 0.3, 0.55
NICE = {"Compose": "Data operation: Compose", "ParseJson": "Data operation: Parse JSON",
        "Table": "Data operation: Create HTML table", "Query": "Data operation: Filter array",
        "InitializeVariable": "Variable: initialize", "SetVariable": "Variable: set"}


def subtitle(a):
    t = a["type"]
    if t == "Recurrence":
        r = a["recurrence"]
        return f"Recurrence: weekly, {r['schedule']['weekDays'][0][:3]} {r['schedule']['hours'][0]}:00 ET"
    if t.startswith("OpenApiConnection"):
        h = a["inputs"]["host"]
        s = f"{h['apiId'].split('shared_')[1]}: {h['operationId']}"
        return s + (f" (timeout {a['limit']['timeout'][2:]})" if "limit" in a else "")
    return NICE.get(t, t)


def leaf(name, a, trigger=False):
    webhook = a["type"] == "OpenApiConnectionWebhook" and not trigger
    face, edge, txt = (NAVY, NAVY, "white") if trigger else ((AMBER, "#8a6410", INK) if webhook else ("white", NAVY, INK))

    def draw(ax, x, y):
        ax.add_patch(FancyBboxPatch((x, y), LW, LH, boxstyle="round,pad=0,rounding_size=0.12",
                                    fc=face, ec=edge, lw=1.4))
        ax.text(x + LW / 2, y + 0.36, textwrap.shorten(name.replace("_", " "), 36), ha="center", va="center",
                fontsize=9, weight="bold", color=txt)
        ax.text(x + LW / 2, y + 0.7, textwrap.shorten(subtitle(a), 52), ha="center", va="center",
                fontsize=7, color="#dbe6f3" if trigger else MUTED if not webhook else INK)
    return {"w": LW, "h": LH, "draw": draw}


def frame(title, body_nodes, labels=None):
    """Container: a header and one or more sub-layouts side by side (If has Yes/No)."""
    w = sum(n["w"] for n in body_nodes) + GX * (len(body_nodes) - 1) + 2 * PAD
    h = HEAD + max(n["h"] for n in body_nodes) + PAD + (0.35 if labels else 0)

    def draw(ax, x, y):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.15",
                                    fc="#eef2f7", ec=NAVY, lw=1.2, ls=(0, (4, 2))))
        ax.text(x + PAD, y + 0.3, title, ha="left", va="center", fontsize=9.5, weight="bold", color=NAVY)
        cx = x + PAD
        for i, n in enumerate(body_nodes):
            top = y + HEAD
            if labels:
                ax.text(cx + n["w"] / 2, top + 0.1, labels[i], ha="center", va="center", fontsize=9,
                        weight="bold", color=NAVY if labels[i] == "Yes" else MUTED)
                top += 0.35
            n["draw"](ax, cx, top)
            cx += n["w"] + GX
    return {"w": w, "h": h, "draw": draw}


def node(name, a):
    if a["type"] == "If":
        yes, no = scope(a.get("actions", {})), scope(a.get("else", {}).get("actions", {}))
        return frame(f"Condition: {name.replace('_', ' ')}", [yes, no], ["Yes", "No"])
    if a["type"] == "Foreach":
        return frame(f"Apply to each: {name.replace('_', ' ')}", [scope(a["actions"])])
    return leaf(name, a)


def scope(actions, trigger=None):
    """Lay out one scope: rows by longest runAfter path; edges drawn between rows."""
    if not actions and not trigger:
        return {"w": LW, "h": 0.5, "draw": lambda ax, x, y: ax.text(x + LW / 2, y + 0.25, "(no actions)",
                                                                    ha="center", va="center", fontsize=8.5, color=MUTED)}
    deps = {k: dict(v.get("runAfter", {})) for k, v in actions.items()}
    nodes = {k: node(k, v) for k, v in actions.items()}
    if trigger:
        tname, tdef = trigger
        for k in deps:
            if not deps[k]:
                deps[k] = {tname: ["Succeeded"]}
        deps[tname], nodes[tname] = {}, leaf(tname, tdef, trigger=True)
    level = {}

    def lvl(k):
        if k not in level:
            level[k] = 1 + max((lvl(p) for p in deps[k]), default=-1)
        return level[k]
    rows = {}
    for k in deps:
        rows.setdefault(lvl(k), []).append(k)
    row_w = {r: sum(nodes[k]["w"] for k in ks) + GX * (len(ks) - 1) for r, ks in rows.items()}
    row_h = {r: max(nodes[k]["h"] for k in ks) for r, ks in rows.items()}
    W = max(row_w.values())
    H = sum(row_h.values()) + GY * (len(rows) - 1)

    def draw(ax, x, y):
        pos, cy = {}, y
        for r in sorted(rows):
            cx = x + (W - row_w[r]) / 2
            for k in rows[r]:
                pos[k] = (cx, cy)
                nodes[k]["draw"](ax, cx, cy)
                cx += nodes[k]["w"] + GX
            cy += row_h[r] + GY
        for k, ps in deps.items():
            for p, status in ps.items():
                (px, py), (kx, ky) = pos[p], pos[k]
                start = (px + nodes[p]["w"] / 2, py + nodes[p]["h"])
                end = (kx + nodes[k]["w"] / 2, ky)
                bad = status != ["Succeeded"]
                ax.annotate("", xy=end, xytext=start, arrowprops=dict(arrowstyle="-|>", color="#a3361f" if bad else NAVY,
                                                                       lw=1.3, ls="--" if bad else "-", shrinkA=0, shrinkB=0))
                if bad:
                    ax.text((start[0] + end[0]) / 2, (start[1] + end[1]) / 2, "if " + " / ".join(status).lower(),
                            ha="center", va="center", fontsize=8, color="#a3361f",
                            bbox=dict(fc=PAPER, ec="none", pad=1))
    return {"w": W, "h": H, "draw": draw}


def render_flow(path, out):
    d = json.loads(path.read_text())["properties"]
    defn = d["definition"]
    tname, tdef = next(iter(defn["triggers"].items()))
    s = scope(defn["actions"], (tname, tdef))
    W, H = max(s["w"] + 1, 14), s["h"] + 1.6
    k = 12 / max(W, 15)  # inches per unit, so wide flows still fit 1200 px
    fig, ax = plt.subplots(figsize=(W * k, H * k))
    ax.set_xlim(0, W)
    ax.set_ylim(H, 0)
    ax.axis("off")
    ax.text(0.5, 0.45, d["displayName"], fontsize=15, weight="bold", color=NAVY, va="center", family="serif")
    ax.text(0.5, 0.95, "Rendered from the flow definition JSON. Amber = waits for a person (approval); "
            "red dashed = runs only on that status.", fontsize=8.5, color=MUTED, va="center")
    s["draw"](ax, (W - s["w"]) / 2, 1.4)
    fig.savefig(out, dpi=100)
    plt.close(fig)


# ---------- charts ----------
def read_csv(name):
    with open(PROC / name) as f:
        return list(csv.DictReader(f))


def style(ax):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.grid(axis="x", color=LINE, lw=0.8)
    ax.set_axisbelow(True)


def chart_regions(summary, out):
    reg = summary["byRegion"]
    names = [r["region"] for r in reg]
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.6))
    for ax, key, title, fmt in [(axes[0], "on_time_pct", "On-time shipping rate (%)", "{:.1f}%"),
                                (axes[1], "exceptions", "Flagged exceptions (count)", "{:d}")]:
        vals = [r[key] for r in reg]
        ax.barh(names, vals, color=NAVY, height=0.55)
        for i, v in enumerate(vals):
            ax.text(v, i, " " + fmt.format(v), va="center", fontsize=10, color=INK)
        ax.set_title(title, loc="left", fontsize=12, weight="bold", color=INK)
        ax.invert_yaxis()
        ax.set_xlim(0, max(vals) * 1.18)
        style(ax)
    fig.suptitle("KPIs by region - simulated run, report date " + summary["reportDate"], x=0.01, ha="left",
                 fontsize=14, weight="bold", color=NAVY)
    fig.text(0.01, 0.01, "Synthetic sample data (240 orders). Computed by src/kpi_sim.py; same rules as the Office Script.",
             fontsize=9, color=MUTED)
    fig.tight_layout(rect=(0, 0.04, 1, 0.95))
    fig.savefig(out, dpi=100)
    plt.close(fig)


def chart_weekly(out):
    rows = read_csv("weekly_on_time.csv")
    x = range(len(rows))
    y = [float(r["on_time_pct"]) for r in rows]
    fig, ax = plt.subplots(figsize=(12, 4.6))
    ax.plot(x, y, color=NAVY, lw=2, marker="o", ms=7)
    for i, r in enumerate(rows):
        ax.text(i, y[i] + 2.5, f"{y[i]:.0f}%", ha="center", fontsize=9, color=INK)
    ax.set_xticks(list(x), [f"{r['week'][5:]}\nn={r['shipped']}" for r in rows], fontsize=9)
    ax.set_ylim(0, 110)
    ax.set_ylabel("On-time %")
    ax.set_xlabel("Week of promised date (Monday, MM-DD); n = shipped orders that week")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.grid(axis="y", color=LINE, lw=0.8)
    ax.set_title("Weekly on-time rate - simulated from synthetic sample data", loc="left", fontsize=14,
                 weight="bold", color=NAVY)
    fig.tight_layout()
    fig.savefig(out, dpi=100)
    plt.close(fig)


def chart_exceptions(summary, out):
    c = Counter()
    for e in summary["exceptions"]:
        for r in e["Reasons"].split("|"):
            c[(r, e["Severity"])] += 1
    reasons = ["LATE", "HIGH_DISCOUNT", "MISSING_DATA"]
    fig, ax = plt.subplots(figsize=(12, 4.6))
    h = 0.36
    for j, (sev, col) in enumerate([("High", NAVY), ("Medium", AMBER)]):
        vals = [c[(r, sev)] for r in reasons]
        ys = [i + (j - 0.5) * h for i in range(len(reasons))]
        ax.barh(ys, vals, height=h - 0.04, color=col, label=f"{sev} severity", edgecolor="#8a6410" if j else NAVY)
        for yy, v in zip(ys, vals):
            ax.text(v, yy, f" {v}", va="center", fontsize=10, color=INK)
    ax.set_yticks(range(len(reasons)), ["Late > 2 days", "Discount > 20%", "Missing data"])
    ax.invert_yaxis()
    style(ax)
    ax.legend(frameon=False, loc="lower right")
    ax.set_xlabel("Exception flags (an order can carry more than one)")
    ax.set_title(f"Why orders were flagged - {len(summary['exceptions'])} exceptions, "
                 f"{summary['kpis']['high_severity']} high severity (synthetic sample data)",
                 loc="left", fontsize=14, weight="bold", color=NAVY)
    fig.tight_layout()
    fig.savefig(out, dpi=100)
    plt.close(fig)


# ---------- simulated summary email ----------
def email(summary, out):
    k = summary["kpis"]
    high = sorted((e for e in summary["exceptions"] if e["Severity"] == "High"), key=lambda e: -e["Amount"])
    subject = (f"Weekly order KPIs - {summary['reportDate']}: {k['on_time_pct']}% on time, "
               f"{k['exceptions']} exceptions")
    H = 10.0 + 0.3 * len(high)
    fig = plt.figure(figsize=(12, H * 0.75))
    ax = fig.add_axes((0, 0, 1, 1))
    ax.set_xlim(0, 16)
    ax.set_ylim(H, 0)
    ax.axis("off")
    ax.add_patch(FancyBboxPatch((0.3, 0.3), 15.4, H - 0.6, boxstyle="round,pad=0,rounding_size=0.2", fc="white", ec=LINE))
    ax.add_patch(FancyBboxPatch((0.3, 0.3), 15.4, 0.6, boxstyle="round,pad=0,rounding_size=0.2", fc=NAVY, ec=NAVY))
    ax.text(0.6, 0.6, "Simulated email (rendered from simulator output, not sent) - synthetic sample data",
            color="white", va="center", fontsize=10)
    y = 1.4
    for lab, val in [("From", "Power Automate <flow@contoso.example>"), ("To", "ops-leads@contoso.example"),
                     ("Subject", subject), ("Importance", "High" if k["high_severity"] else "Normal")]:
        ax.text(0.7, y, lab + ":", fontsize=10, color=MUTED, weight="bold")
        ax.text(2.4, y, val, fontsize=10, color=INK)
        y += 0.42
    ax.plot([0.7, 15.3], [y, y], color=LINE)
    y += 0.7
    ax.text(0.7, y, "Weekly order KPIs", fontsize=16, weight="bold", color=NAVY, family="serif")
    y += 0.5
    tiles = [("Orders", f"{k['orders']}"), ("Revenue", f"${k['revenue']:,.0f}"), ("On time", f"{k['on_time_pct']}%"),
             ("Avg lead", f"{k['avg_lead_days']} d"), ("Open", f"{k['open_backlog']} ({k['open_overdue']} overdue)"),
             ("Exceptions", f"{k['exceptions']} ({k['high_severity']} high)")]
    for i, (lab, val) in enumerate(tiles):
        x = 0.7 + i * 2.45
        ax.add_patch(FancyBboxPatch((x, y), 2.3, 1.1, boxstyle="round,pad=0,rounding_size=0.1", fc="#eef2f7", ec="none"))
        ax.text(x + 0.15, y + 0.35, lab, fontsize=9, color=MUTED)
        ax.text(x + 0.15, y + 0.8, val, fontsize=11.5 if len(val) < 12 else 9.5, weight="bold", color=INK)
    y += 1.6

    def table(y, title, header, rows, xs):
        ax.text(0.7, y, title, fontsize=12, weight="bold", color=NAVY)
        y += 0.45
        ax.add_patch(plt.Rectangle((0.7, y - 0.2), 14.6, 0.4, fc=NAVY))
        for x, hcell in zip(xs, header):
            ax.text(x, y, hcell, fontsize=9, color="white", weight="bold", va="center")
        for i, r in enumerate(rows):
            y += 0.3 if i == 0 else 0.3
            y = y if i else y + 0.1
            if i % 2:
                ax.add_patch(plt.Rectangle((0.7, y - 0.15), 14.6, 0.3, fc="#f3f5f8"))
            for x, cell in zip(xs, r):
                ax.text(x, y, str(cell), fontsize=9, color=INK, va="center")
        return y + 0.6
    xs6 = [0.9, 3.3, 5.3, 7.6, 10.2, 12.4]
    y = table(y, "By region", ["Region", "Orders", "On-time %", "Avg lead (days)", "Open", "Exceptions"],
              [[r["region"], r["orders"], r["on_time_pct"], r["avg_lead_days"], r["open_backlog"], r["exceptions"]]
               for r in summary["byRegion"]], xs6)
    y = table(y, f"High-severity exceptions ({len(high)})", ["OrderID", "Region", "Amount", "DaysLate", "Reasons", "Severity"],
              [[e["OrderID"], e["Region"], f"{e['Amount']:,.2f}", e["DaysLate"], e["Reasons"], e["Severity"]] for e in high],
              [0.9, 3.3, 5.3, 7.6, 9.4, 13.2])
    ax.text(0.7, y, f"All {k['exceptions']} exceptions were logged to the KPI Exceptions list for approval.",
            fontsize=9.5, color=MUTED)
    fig.savefig(out, dpi=100)
    plt.close(fig)


# ---------- cover ----------
def cover(summary, out):
    k = summary["kpis"]
    fig = plt.figure(figsize=(12, 6.75))
    ax = fig.add_axes((0, 0, 1, 1))
    ax.set_xlim(0, 12)
    ax.set_ylim(6.75, 0)
    ax.axis("off")
    ax.add_patch(plt.Rectangle((0, 0), 12, 2.2, fc=NAVY))
    ax.text(0.6, 0.75, "POWER AUTOMATE", color=AMBER, fontsize=13, weight="bold")
    ax.text(0.6, 1.4, "Automated KPI report + exception approvals", color="white", fontsize=25,
            weight="bold", family="serif")
    ax.text(0.6, 1.9, "Excel + Office Script -> email/Teams -> approvals with escalation -> Forms intake",
            color="#d3deec", fontsize=12.5)
    steps = [("1", "Weekly KPI report", "Excel table + Office Script\nemail + Teams post"),
             ("2", "Exception approval", "48h / 72h timeouts\nescalate, then expire"),
             ("3", "Forms intake", "validate response\nSharePoint list item")]
    for i, (n, t, s) in enumerate(steps):
        x = 0.6 + i * 3.75
        ax.add_patch(FancyBboxPatch((x, 2.7), 3.35, 1.55, boxstyle="round,pad=0,rounding_size=0.12",
                                    fc="white", ec=NAVY, lw=1.6))
        ax.add_patch(plt.Circle((x + 0.45, 3.2), 0.27, fc=AMBER, ec="none"))
        ax.text(x + 0.45, 3.2, n, ha="center", va="center", weight="bold", color=NAVY, fontsize=13)
        ax.text(x + 0.85, 3.2, t, va="center", weight="bold", color=NAVY, fontsize=13)
        ax.text(x + 0.3, 3.85, s, va="center", color=MUTED, fontsize=10.5, linespacing=1.4)
        if i < 2:
            ax.annotate("", xy=(x + 3.72, 3.47), xytext=(x + 3.38, 3.47),
                        arrowprops=dict(arrowstyle="-|>", color=NAVY, lw=1.8))
    tiles = [(f"{k['orders']}", "orders simulated"), (f"{k['on_time_pct']}%", "shipped on time"),
             (f"{k['exceptions']}", "exceptions flagged"), (f"{k['high_severity']}", "high severity")]
    for i, (v, l) in enumerate(tiles):
        x = 0.6 + i * 2.8
        ax.text(x, 5.15, v, fontsize=30, weight="bold", color=NAVY, family="serif")
        ax.text(x, 5.65, l, fontsize=11.5, color=MUTED)
    ax.text(0.6, 6.3, "Python simulator + tests mirror the Office Script logic. Synthetic sample data. "
            "Not run in a Power Automate tenant.", fontsize=10, color=MUTED)
    fig.savefig(out, dpi=100)
    plt.close(fig)


def main():
    IMG.mkdir(exist_ok=True)
    for f in sorted((ROOT / "src" / "flows").glob("*.json")):
        render_flow(f, IMG / f"flow_{f.stem}.png")
    summary = json.loads((PROC / "summary.json").read_text())
    chart_regions(summary, IMG / "kpi_by_region.png")
    chart_weekly(IMG / "weekly_on_time.png")
    chart_exceptions(summary, IMG / "exceptions_by_reason.png")
    email(summary, IMG / "summary_email.png")
    cover(summary, IMG / "cover.png")
    for p in sorted(IMG.glob("*.png")):
        print(f"{p.name}: {p.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
