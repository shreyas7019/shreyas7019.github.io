# Global Energy & CO2 Executive Dashboard (Power BI kit)

**The question:** how fast are global CO2 emissions still growing, who emits the most in total and per
person, and how quickly is the energy mix moving to low-carbon sources?

This is a buildable Power BI kit: star-schema CSVs, Power Query M, DAX measures (including YoY and
per-capita), a theme and a page-by-page report spec. Power BI Desktop is not available on the Linux
machine this was built on, so the `.pbix` was **not** built here. All images are
**previews rendered in Python** from the same CSVs, not Power BI screenshots.

## Data

| Source | URL | License |
|---|---|---|
| OWID CO2 and greenhouse gas emissions | https://github.com/owid/co2-data (`owid-co2-data.csv`) | CC BY 4.0 |
| OWID Energy data | https://github.com/owid/energy-data (`owid-energy-data.csv`) | CC BY 4.0 |
| ISO-3166 countries with regional codes (UN M49 regions) | https://github.com/lukes/ISO-3166-Countries-with-Regional-Codes | CC BY-SA 4.0 |

Data by Our World in Data (Global Carbon Budget, Energy Institute Statistical Review, Ember and
others as credited in the OWID repos). Files downloaded on 2026-12-14.
`data/raw/` keeps only the filtered extract (years 2000 onward, ISO countries plus the World row,
needed columns); the full ~25 MB files are fetched by `src/download.sh` and not kept.

## Method

1. `src/download.sh` fetches the three source files into `data/raw/cache/`.
2. `src/build_data.py` filters to 2000+ and real countries, writes the raw extracts, then reshapes into a
   star schema in `data/processed/`: 3 fact tables (emissions by fuel, energy by source, population/GDP)
   and 4 dimensions (country with UN region, year, emission source, energy source). Self-checks: the fuel
   components add back to OWID's total `co2`, and every fact row joins to `DimCountry`.
   Output: 24,916 emission rows, 16,506 energy rows, 5,746 population rows, 233 countries.
3. `src/powerbi/` holds the kit: `queries.pq` (M), `measures.dax`, `theme.json`, `report_spec.json`.
4. `src/render_previews.py` recomputes the DAX measures in pandas (same definitions: sum of countries,
   YoY = this year vs `Year - 1`, per capita = CO2 x 1e6 / population), writes
   `data/processed/kpi_summary.csv` and `kpi_by_year.csv`, and renders the previews in `images/`.

## Key findings (all from `kpi_summary.csv` / `kpi_by_year.csv`)

- **Emissions still rising, slowly.** Fossil and industry CO2 (sum of countries) was 37,453 Mt in 2024,
  +1.1% YoY and +51.5% vs 2000 (24,716 Mt). The 2025 figure is 37,748 Mt (+0.8%).
  The only big fall was 2020 (-4.4%), fully reversed in 2021 (+5.1%).
- **Per capita is flat.** 4.59 t per person in 2024 (+0.2% YoY) and 4.59 t in 2025 (-0.1%), up from
  4.01 t in 2000. Growth in totals now roughly tracks population growth.
- **Concentrated.** The top 10 countries emitted 71.2% of the 2024 total; China alone 33.1% (12,401 Mt),
  then the United States (4,912 Mt) and India (3,176 Mt).
- **Per capita tells a different story.** Among countries with 10m+ people, the UAE (20.4 t) and Saudi
  Arabia (18.6 t) lead; by region in 2025, Oceania 9.2 t, Americas 7.0 t, Europe 6.5 t, Asia 4.9 t,
  Africa 1.0 t.
- **Energy transition is accelerating but small.** Low-carbon sources (nuclear, hydro, wind, solar, other
  renewables) were 18.0% of primary energy in 2024 (+0.93 pp YoY), up from 13.7% in 2000. Total primary
  energy still grew 2.6% in 2024, so fossil use kept rising in absolute terms.

## Reproduce

```bash
cd projects/powerbi-energy-emissions
pip install pandas matplotlib
bash src/download.sh            # full source files -> data/raw/cache/
python3 src/build_data.py       # raw extracts + star schema -> data/raw, data/processed
python3 src/render_previews.py  # KPI check tables + images/*.png
rm -rf data/raw/cache           # optional: drop the full downloads
```

## Open the generated Power BI Project (PBIP)
`powerbi/EnergyEmissions.pbip` with `EnergyEmissions.SemanticModel/` (TMDL: tables, relationships, all measures, M partitions) and
`EnergyEmissions.Report/` (PBIR: pages and visuals bound to the model, theme applied). `powerbi/EnergyEmissions-pbip.zip` is a
downloadable copy that also holds `data/processed/` so the relative path resolves.

**Open `EnergyEmissions.pbip` in Power BI Desktop (June 2025 release or later; enable the Power BI Project (.pbip) and
PBIR preview features under File > Options > Preview features if it asks) > Home > Refresh > File > Save as .pbix.**

- The parameter `DataFolder` defaults to the relative path `..\data\processed\`. If Refresh cannot find the CSVs, use
  Home > Transform data > Edit parameters and paste the absolute folder path, ending in `\`.
- Not generated (set by hand, see `report_spec.json`): the Top N 10 filters, the Population >= 10,000,000 visual filter, data bars on the matrix, the callout colour rule (field value `KPI Colour CO2 YoY`), the default Year = 2024, slicer sync across pages, 'Edit interactions' (Year slicer off the trend visuals), tile style on the Region slicer and binding the tooltip page to the bar chart and matrix (the bar charts are sorted descending instead of Top N).
- Rebuild or check: `python3 src/build_pbip.py` then `python3 src/check_pbip.py` (needs only the standard library).

**Status: generated to the documented PBIP / TMDL / PBIR formats but NOT opened in Power BI Desktop here.** The
JSON files were validated against Microsoft's published schemas and `check_pbip.py` confirms that every
measure, column, relationship and visual field resolves. The DAX, TMDL and M syntax is unverified, and the
previews in `images/` remain Python-rendered, not Power BI screenshots.

## Or build the .pbix by hand from the kit (about 30 minutes)

1. **Load (8 min).** Power BI Desktop > Transform data > Manage parameters: create text parameter
   `DataFolder` = the full path to `data/processed\`. Create a blank query `LoadCsv` and paste the function
   from `src/powerbi/queries.pq` (uncheck *Enable load*). Add one blank query per table (`DimCountry`,
   `DimYear`, `DimEmissionSource`, `DimEnergySource`, `FactEmissions`, `FactEnergy`, `FactPopulation`),
   paste each block, Close & Apply.
2. **Model (5 min).** In Model view create the 8 relationships listed in `report_spec.json`
   (many-to-one, single direction). Sort `EmissionSource` and `EnergySource` by `SortOrder`. Hide fact keys.
3. **Measures (7 min).** Enter data > table `_Measures`; add each measure from `measures.dax` and set
   the format string noted beside it.
4. **Theme (1 min).** View > Themes > Browse for themes > `src/powerbi/theme.json`.
5. **Pages (10 min).** Build the 3 pages and the tooltip page in `report_spec.json`. Set the Year
   slicer to 2024 and check the cards against `data/processed/kpi_summary.csv` (column `Year 2024`).

## File map

```
README.md, index.html
src/download.sh               fetch source CSVs
src/build_data.py             filter + star schema + self-checks
src/render_previews.py        DAX-equivalent KPIs + Python previews
src/build_pbip.py            generates powerbi/ (PBIP + zip) from the files below
src/check_pbip.py            validates the generated PBIP
powerbi/EnergyEmissions.pbip, .SemanticModel/, .Report/, EnergyEmissions-pbip.zip   Power BI Project (not opened in Desktop)
src/powerbi/queries.pq        Power Query M
src/powerbi/measures.dax      DAX measures (YoY, per capita, energy share, rank)
src/powerbi/theme.json        report theme (navy / amber)
src/powerbi/report_spec.json  model, relationships, pages, visuals, fields
data/raw/*_extract.csv        filtered source extracts
data/processed/Dim*.csv, Fact*.csv   star schema
data/processed/kpi_summary.csv, kpi_by_year.csv   verified KPI values
images/cover.png + 01-04      previews rendered in Python
```

## Limitations

- **Not built in Power BI.** The M, DAX and theme were written against Power BI syntax but not executed
  in Power BI Desktop; the pandas mirror verifies the numbers, not the DAX itself.
- **PBIP not opened in Power BI Desktop.** `powerbi/` follows the documented formats and passes the schema and reference checks, but the DAX/TMDL/M syntax is unverified; relative-path resolution of the CSV parameter is also untested.
- **Sum of countries, not OWID "World".** Country totals exclude international aviation and shipping and
  some unallocated emissions: they are 96.9% of OWID's World CO2 in 2024. Country energy totals are 94.9%
  of OWID's World primary energy (fuel detail is not published for every small country).
- **CO2 only from fossil fuels and industry**; land-use change and other greenhouse gases are excluded.
- **Primary energy uses OWID's substitution method** for non-fossil sources, which raises their share
  compared with a direct-equivalent method.
- **Data year mismatch.** CO2 runs to 2025 (latest values are preliminary estimates), energy to 2024 and
  GDP only to 2022, so `CO2 per $1k GDP (kg)` is blank for recent years and is not used on any page.
- Regions follow the UN M49 grouping ("Americas" combines North and Latin America). Antarctica and
  Netherlands Antilles have no region (shown as "Unassigned"); Taiwan was set to Asia / Eastern Asia by hand.
