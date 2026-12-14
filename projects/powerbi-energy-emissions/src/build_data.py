"""Filter the OWID CO2 + energy files to a small extract and write the Power BI star-schema CSVs.

Run: python3 src/build_data.py   (after src/download.sh)
"""
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CACHE, RAW, OUT = ROOT / "data/raw/cache", ROOT / "data/raw", ROOT / "data/processed"
FIRST_YEAR = 2000

CO2_COLS = ["coal_co2", "oil_co2", "gas_co2", "cement_co2", "flaring_co2", "other_industry_co2"]
ENERGY_COLS = ["coal_consumption", "oil_consumption", "gas_consumption", "nuclear_consumption",
               "hydro_consumption", "wind_consumption", "solar_consumption", "other_renewable_consumption"]

# --- raw extracts (kept in repo; the full files are not) ---
co2 = pd.read_csv(CACHE / "owid-co2-data.csv",
                  usecols=["country", "year", "iso_code", "population", "gdp", "co2", *CO2_COLS])
co2 = co2[(co2.year >= FIRST_YEAR) & (co2.iso_code.notna() | (co2.country == "World"))]
co2.to_csv(RAW / "owid_co2_extract.csv", index=False)

energy = pd.read_csv(CACHE / "owid-energy-data.csv",
                     usecols=["country", "year", "iso_code", "primary_energy_consumption", *ENERGY_COLS])
energy = energy[(energy.year >= FIRST_YEAR) & (energy.iso_code.notna() | (energy.country == "World"))]
energy.to_csv(RAW / "owid_energy_extract.csv", index=False)

regions = pd.read_csv(CACHE / "iso3166-regions.csv", usecols=["name", "alpha-3", "region", "sub-region"])
regions.to_csv(RAW / "iso3166_regions_extract.csv", index=False)

# --- star schema (countries only; World kept in raw extract for reconciliation) ---
c = co2[co2.iso_code.notna()]
e = energy[energy.iso_code.notna()]
assert not c.iso_code.str.startswith("OWID").any()

dim_country = (pd.concat([c, e])[["iso_code", "country"]].drop_duplicates("iso_code")
               .merge(regions, left_on="iso_code", right_on="alpha-3", how="left")
               .rename(columns={"iso_code": "ISO3", "country": "Country", "region": "Region",
                                "sub-region": "SubRegion"})[["ISO3", "Country", "Region", "SubRegion"]]
               .assign(Region=lambda d: d.Region.mask(d.ISO3 == "TWN", "Asia"),  # source leaves Taiwan blank
                       SubRegion=lambda d: d.SubRegion.mask(d.ISO3 == "TWN", "Eastern Asia"))
               .fillna({"Region": "Unassigned", "SubRegion": "Unassigned"}).sort_values("Country"))
dim_country.to_csv(OUT / "DimCountry.csv", index=False)

years = range(FIRST_YEAR, int(max(c.year.max(), e.year.max())) + 1)
pd.DataFrame({"Year": years, "Decade": [f"{y // 10 * 10}s" for y in years]}).to_csv(OUT / "DimYear.csv", index=False)

emis_names = {"coal_co2": "Coal", "oil_co2": "Oil", "gas_co2": "Gas", "cement_co2": "Cement",
              "flaring_co2": "Flaring", "other_industry_co2": "Other industry"}
pd.DataFrame({"EmissionSource": list(emis_names.values()), "SortOrder": range(1, 7)}).to_csv(
    OUT / "DimEmissionSource.csv", index=False)

energy_names = {"coal_consumption": ("Coal", "Fossil"), "oil_consumption": ("Oil", "Fossil"),
                "gas_consumption": ("Gas", "Fossil"), "nuclear_consumption": ("Nuclear", "Low-carbon"),
                "hydro_consumption": ("Hydro", "Low-carbon"), "wind_consumption": ("Wind", "Low-carbon"),
                "solar_consumption": ("Solar", "Low-carbon"),
                "other_renewable_consumption": ("Other renewables", "Low-carbon")}
pd.DataFrame([(n, g, i) for i, (n, g) in enumerate(energy_names.values(), 1)],
             columns=["EnergySource", "SourceGroup", "SortOrder"]).to_csv(OUT / "DimEnergySource.csv", index=False)

fact_emis = (c.melt(id_vars=["iso_code", "year"], value_vars=CO2_COLS, var_name="col", value_name="CO2_Mt")
             .dropna(subset=["CO2_Mt"]))
fact_emis = fact_emis.assign(EmissionSource=fact_emis.col.map(emis_names)).rename(
    columns={"iso_code": "ISO3", "year": "Year"})[["ISO3", "Year", "EmissionSource", "CO2_Mt"]]
fact_emis.to_csv(OUT / "FactEmissions.csv", index=False)

fact_energy = (e.melt(id_vars=["iso_code", "year"], value_vars=ENERGY_COLS, var_name="col",
                      value_name="Consumption_TWh").dropna(subset=["Consumption_TWh"]))
fact_energy = fact_energy.assign(EnergySource=fact_energy.col.map(lambda k: energy_names[k][0])).rename(
    columns={"iso_code": "ISO3", "year": "Year"})[["ISO3", "Year", "EnergySource", "Consumption_TWh"]]
fact_energy.to_csv(OUT / "FactEnergy.csv", index=False)

fact_pop = c.rename(columns={"iso_code": "ISO3", "year": "Year", "population": "Population",
                             "gdp": "GDP_USD"})[["ISO3", "Year", "Population", "GDP_USD"]].dropna(subset=["Population"])
fact_pop.to_csv(OUT / "FactPopulation.csv", index=False)

# --- self-checks ---
# Source components must add back to OWID's total co2 (within rounding).
comp = fact_emis.groupby(["ISO3", "Year"]).CO2_Mt.sum()
tot = c.set_index(["iso_code", "year"]).co2.dropna()
diff = (comp.reindex(tot.index).fillna(0) - tot).abs()
assert (diff < 0.01 + tot * 0.001).mean() > 0.99, f"component mismatch rows: {(diff > 0.01).sum()}"
assert set(fact_emis.ISO3) <= set(dim_country.ISO3)
missing_energy_iso = sorted(set(fact_energy.ISO3) - set(dim_country.ISO3))
assert not missing_energy_iso, missing_energy_iso  # every fact row must join to DimCountry
print(f"rows: emissions={len(fact_emis)} energy={len(fact_energy)} population={len(fact_pop)} "
      f"countries={len(dim_country)} unassigned_region={sorted(dim_country[dim_country.Region == 'Unassigned'].Country)} "
      f"energy ISO3 not in DimCountry={missing_energy_iso}")
