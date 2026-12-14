"""Compute the report KPIs exactly as the DAX measures define them, and render Python previews
of the planned Power BI pages.  Run: python3 src/render_previews.py  (after src/build_data.py)
"""
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
P, IMG = ROOT / "data/processed", ROOT / "images"
NAVY, AMBER, PAPER, MUTED, LINE = "#13294b", "#f2b632", "#faf8f3", "#4a586b", "#ddd8cc"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11, "axes.edgecolor": LINE,
                     "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": MUTED,
                     "axes.spines.top": False, "axes.spines.right": False, "figure.facecolor": PAPER,
                     "axes.facecolor": PAPER, "axes.titleweight": "bold", "axes.titlecolor": NAVY,
                     "axes.titlesize": 13, "axes.titlelocation": "left"})
CAPTION = "Preview rendered in Python from the Power BI kit data. Source: Our World in Data (CC BY 4.0)."

country = pd.read_csv(P / "DimCountry.csv")
emis = pd.read_csv(P / "FactEmissions.csv")
energy = pd.read_csv(P / "FactEnergy.csv").merge(pd.read_csv(P / "DimEnergySource.csv"), on="EnergySource")
pop = pd.read_csv(P / "FactPopulation.csv")

co2_y = emis.groupby("Year").CO2_Mt.sum()                    # [Total CO2 (Mt)] by year
pop_y = pop.groupby("Year").Population.sum()                 # [Population] by year
pc_y = co2_y * 1e6 / pop_y                                    # [CO2 per Capita (t)]
en_y = energy.groupby("Year").Consumption_TWh.sum()          # [Primary Energy (TWh)]
lc_y = energy[energy.SourceGroup == "Low-carbon"].groupby("Year").Consumption_TWh.sum() / en_y  # [Low-carbon Share %]
co2_c = emis.groupby(["Year", "ISO3"]).CO2_Mt.sum().rename("CO2_Mt").reset_index().merge(country, on="ISO3")


def kpis(year):
    """Python mirror of measures.dax for one selected year, all countries."""
    py = year - 1
    top = co2_c[co2_c.Year == year].nlargest(10, "CO2_Mt")
    return {
        "Selected Year": year,
        "Total CO2 (Mt)": co2_y[year], "CO2 PY (Mt)": co2_y[py],
        "CO2 YoY %": co2_y[year] / co2_y[py] - 1, "CO2 vs 2000 %": co2_y[year] / co2_y[2000] - 1,
        "CO2 per Capita (t)": pc_y[year], "CO2 per Capita YoY %": pc_y[year] / pc_y[py] - 1,
        "Primary Energy (TWh)": en_y.get(year), "Energy YoY %": en_y[year] / en_y[py] - 1 if year in en_y else None,
        "Low-carbon Share %": lc_y.get(year),
        "Low-carbon Share YoY (pp)": (lc_y[year] - lc_y[py]) * 100 if year in lc_y else None,
        "Top 10 share of CO2 %": top.CO2_Mt.sum() / co2_y[year],
        "Top emitter": f"{top.iloc[0].Country} ({top.iloc[0].CO2_Mt / co2_y[year]:.1%})",
    }


# --- KPI table (the numbers quoted in README / index.html come from here) ---
YEAR = int(min(co2_y.index.max(), en_y.index.max()))     # latest year with both CO2 and energy data
LATEST_CO2 = int(co2_y.index.max())
raw_c = pd.read_csv(ROOT / "data/raw/owid_co2_extract.csv")
raw_e = pd.read_csv(ROOT / "data/raw/owid_energy_extract.csv")
world_co2 = raw_c[raw_c.country == "World"].set_index("year").co2
world_en = raw_e[raw_e.country == "World"].set_index("year").primary_energy_consumption
rows = [kpis(YEAR), kpis(LATEST_CO2)]
summary = pd.DataFrame(rows)
summary["Country-sum / OWID World CO2 %"] = [co2_y[y] / world_co2[y] for y in summary["Selected Year"]]
summary["Country-sum / OWID World energy %"] = [en_y[y] / world_en[y] if y in en_y else None
                                                 for y in summary["Selected Year"]]
summary.T.to_csv(P / "kpi_summary.csv", header=[f"Year {y}" for y in summary["Selected Year"]])
print(summary.T.to_string())
by_year = pd.DataFrame({"Total CO2 (Mt)": co2_y, "CO2 YoY %": co2_y.pct_change(), "CO2 per Capita (t)": pc_y,
                        "Primary Energy (TWh)": en_y, "Low-carbon Share %": lc_y}).round(4)
by_year.index.name = "Year"
by_year.to_csv(P / "kpi_by_year.csv")

# self-checks: shares are proportions, YoY consistent with PY, coverage close to World
k = rows[0]
assert 0 < k["Low-carbon Share %"] < 1 and 0 < k["Top 10 share of CO2 %"] < 1
assert abs(k["Total CO2 (Mt)"] - k["CO2 PY (Mt)"] * (1 + k["CO2 YoY %"])) < 1e-6
assert summary["Country-sum / OWID World CO2 %"].between(0.9, 1.0).all()


def save(fig, name, w=12, h=6.75):
    fig.set_size_inches(w, h)
    fig.text(0.01, 0.012, CAPTION, fontsize=8.5, color=MUTED)
    fig.savefig(IMG / name, dpi=100)
    plt.close(fig)


def mt(v):
    return f"{v / 1000:,.1f} Gt"


# --- 01 Global CO2 trend + YoY ---
fig, (a1, a2) = plt.subplots(2, 1, sharex=True, gridspec_kw={"height_ratios": [2.2, 1], "hspace": 0.12})
a1.plot(co2_y.index, co2_y / 1000, color=NAVY, lw=2.6)
a1.scatter([LATEST_CO2], [co2_y[LATEST_CO2] / 1000], color=AMBER, zorder=3, s=60, edgecolor=NAVY)
a1.annotate(f"{LATEST_CO2}: {mt(co2_y[LATEST_CO2])}", (LATEST_CO2, co2_y[LATEST_CO2] / 1000),
            xytext=(-150, -6), textcoords="offset points", color=NAVY, fontweight="bold")
a1.set_ylabel("Fossil + industry CO2 (Gt)")
a1.set_title("Page 1 - Global CO2 emissions, sum of countries, 2000 onward")
a1.grid(axis="y", color=LINE)
yoy = co2_y.pct_change().dropna() * 100
a2.bar(yoy.index, yoy, color=[AMBER if v >= 0 else NAVY for v in yoy])
a2.axhline(0, color=MUTED, lw=0.8)
a2.set_ylabel("YoY %")
a2.text(0.995, 0.92, "amber = rise, navy = fall", transform=a2.transAxes, ha="right", fontsize=9, color=MUTED)
fig.subplots_adjust(left=0.08, right=0.97, top=0.93, bottom=0.1)
save(fig, "01_co2_trend_yoy.png")

# --- 02 Top emitters: total vs per capita ---
cy = co2_c[co2_c.Year == YEAR].merge(pop[pop.Year == YEAR], on=["ISO3", "Year"])
cy["pc"] = cy.CO2_Mt * 1e6 / cy.Population
top_tot = cy.nlargest(10, "CO2_Mt").iloc[::-1]
top_pc = cy[cy.Population >= 10e6].nlargest(10, "pc").iloc[::-1]
fig, (b1, b2) = plt.subplots(1, 2, gridspec_kw={"wspace": 0.55})
b1.barh(top_tot.Country, top_tot.CO2_Mt, color=NAVY)
for i, v in enumerate(top_tot.CO2_Mt):
    b1.text(v, i, f" {v:,.0f}", va="center", fontsize=9, color=NAVY)
b1.set_title(f"Top 10 emitters, {YEAR} (Mt CO2)")
b1.set_xlim(0, top_tot.CO2_Mt.max() * 1.18)
b2.barh(top_pc.Country, top_pc.pc, color=AMBER, edgecolor=NAVY, lw=0.6)
for i, v in enumerate(top_pc.pc):
    b2.text(v, i, f" {v:.1f}", va="center", fontsize=9, color=NAVY)
b2.axvline(pc_y[YEAR], color=NAVY, ls="--", lw=1)
b2.text(pc_y[YEAR], -0.9, f" world avg {pc_y[YEAR]:.1f} t", fontsize=9, color=NAVY)
b2.set_title(f"Top 10 per capita (t), pop. >= 10m, {YEAR}")
b2.set_xlim(0, top_pc.pc.max() * 1.18)
for ax in (b1, b2):
    ax.tick_params(axis="y", length=0)
fig.subplots_adjust(left=0.15, right=0.97, top=0.9, bottom=0.1)
save(fig, "02_top_emitters_total_vs_per_capita.png")

# --- 03 Energy mix ---
order = pd.read_csv(P / "DimEnergySource.csv").sort_values("SortOrder")
mix = energy.pivot_table(index="Year", columns="EnergySource", values="Consumption_TWh", aggfunc="sum")[order.EnergySource]
colors = ["#13294b", "#3d5a80", "#8fa9c7", "#7a7a7a", "#5b8fb9", "#f2b632", "#f7d27a", "#b5651d"]
fig, (c1, c2) = plt.subplots(1, 2, gridspec_kw={"width_ratios": [1.6, 1], "wspace": 0.28})
c1.stackplot(mix.index, (mix / 1000).T.values, labels=mix.columns, colors=colors, alpha=0.95)
c1.set_title("Page 3 - Primary energy by source (PWh)")
c1.legend(loc="upper left", fontsize=8.5, ncol=2, frameon=False)
c1.set_xlim(mix.index.min(), mix.index.max())
c2.plot(lc_y.index, lc_y * 100, color=NAVY, lw=2.6)
c2.annotate(f"{lc_y.iloc[-1]:.1%}", (lc_y.index[-1], lc_y.iloc[-1] * 100), xytext=(-40, 8),
            textcoords="offset points", color=NAVY, fontweight="bold")
c2.annotate(f"{lc_y.iloc[0]:.1%}", (lc_y.index[0], lc_y.iloc[0] * 100), xytext=(0, 8),
            textcoords="offset points", color=NAVY, fontweight="bold")
c2.set_title("Low-carbon share of energy (%)")
c2.grid(axis="y", color=LINE)
fig.subplots_adjust(left=0.07, right=0.97, top=0.9, bottom=0.1)
save(fig, "03_energy_mix.png")

# --- 04 Per capita by region ---
reg = co2_c.groupby(["Year", "Region"]).CO2_Mt.sum().reset_index().merge(
    pop.merge(country, on="ISO3").groupby(["Year", "Region"]).Population.sum().reset_index(), on=["Year", "Region"])
reg = reg[reg.Region != "Unassigned"].assign(pc=lambda d: d.CO2_Mt * 1e6 / d.Population)
fig, ax = plt.subplots()
pal = {"Americas": NAVY, "Europe": "#5b8fb9", "Asia": AMBER, "Oceania": "#b5651d", "Africa": "#7a7a7a"}
for r, g in reg.groupby("Region"):
    ax.plot(g.Year, g.pc, color=pal.get(r, MUTED), lw=2.4)
    ax.text(g.Year.iloc[-1] + 0.3, g.pc.iloc[-1], f"{r} {g.pc.iloc[-1]:.1f}", va="center", color=pal.get(r, MUTED),
            fontweight="bold", fontsize=10)
ax.plot(pc_y.index, pc_y, color=NAVY, ls=":", lw=1.6)
ax.text(pc_y.index[0], pc_y.iloc[0] + 0.25, "World", color=NAVY, fontsize=9)
ax.set_xlim(pc_y.index.min(), pc_y.index.max() + 4)
ax.set_title("Page 2 - CO2 per capita by region (t per person)")
ax.grid(axis="y", color=LINE)
fig.subplots_adjust(left=0.06, right=0.97, top=0.92, bottom=0.1)
save(fig, "04_per_capita_by_region.png")

# --- cover: executive overview page mock (1200x675) ---
fig = plt.figure()
fig.patches.append(plt.Rectangle((0, 0.89), 1, 0.11, transform=fig.transFigure, color=NAVY))
fig.text(0.03, 0.935, "Global Energy & CO2 - Executive Overview", color="white", fontsize=20, fontweight="bold")
fig.text(0.97, 0.935, f"Year: {YEAR}", color=AMBER, fontsize=14, fontweight="bold", ha="right")
tiles = [("Total CO2", mt(k["Total CO2 (Mt)"]), f"{k['CO2 YoY %']:+.1%} YoY"),
         ("CO2 per capita", f"{k['CO2 per Capita (t)']:.2f} t", f"{k['CO2 per Capita YoY %']:+.1%} YoY"),
         ("Primary energy", f"{k['Primary Energy (TWh)'] / 1000:,.0f} PWh", f"{k['Energy YoY %']:+.1%} YoY"),
         ("Low-carbon share", f"{k['Low-carbon Share %']:.1%}", f"{k['Low-carbon Share YoY (pp)']:+.2f} pp YoY")]
for i, (t, v, d) in enumerate(tiles):
    x = 0.03 + i * 0.24
    fig.patches.append(plt.Rectangle((x, 0.66), 0.22, 0.19, transform=fig.transFigure, facecolor="white",
                                     edgecolor=LINE, lw=1))
    fig.patches.append(plt.Rectangle((x, 0.66), 0.006, 0.19, transform=fig.transFigure, color=AMBER))
    fig.text(x + 0.02, 0.805, t, fontsize=12, color=MUTED)
    fig.text(x + 0.02, 0.725, v, fontsize=24, color=NAVY, fontweight="bold")
    fig.text(x + 0.02, 0.68, d, fontsize=11, color=NAVY)
ax1 = fig.add_axes([0.06, 0.1, 0.5, 0.47])
ax1.plot(co2_y.index, co2_y / 1000, color=NAVY, lw=2.6)
ax1.fill_between(co2_y.index, co2_y / 1000, co2_y.min() / 1000 * 0.95, color=NAVY, alpha=0.08)
ax1.set_ylim(co2_y.min() / 1000 * 0.95, co2_y.max() / 1000 * 1.04)
ax1.set_title("CO2 emissions (Gt)", fontsize=12)
ax1.grid(axis="y", color=LINE)
ax2 = fig.add_axes([0.72, 0.1, 0.25, 0.47])
t5 = top_tot.iloc[-5:]
ax2.barh(t5.Country, t5.CO2_Mt / 1000, color=[AMBER if j == 4 else NAVY for j in range(5)])
ax2.set_title(f"Top 5 emitters (Gt), {YEAR}", fontsize=12)
ax2.tick_params(axis="y", length=0)
save(fig, "cover.png")

for f in sorted(IMG.glob("*.png")):
    print(f.name, f"{f.stat().st_size / 1024:.0f} KB")
    assert f.stat().st_size <= 400 * 1024, f
