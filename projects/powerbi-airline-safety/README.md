# Airline Safety & Reliability: a Power BI kit

**Question:** Have airline incident and fatal-accident rates fallen between 1985-1999 and 2000-2014, and does an airline's earlier safety record predict its later one?

## Data
- Source: FiveThirtyEight `airline-safety` dataset, compiled from the Aviation Safety Network
  - https://raw.githubusercontent.com/fivethirtyeight/data/master/airline-safety/airline-safety.csv
  - https://github.com/fivethirtyeight/data/tree/master/airline-safety
- License: Creative Commons Attribution 4.0 (https://github.com/fivethirtyeight/data/blob/master/LICENSE)
- 56 airlines; counts of incidents, fatal accidents and fatalities for 1985-1999 and 2000-2014, plus available seat km (ASK) per week. An asterisk in the source name means regional subsidiaries are included.
- The FAA accident/incident page (www.faa.gov/data_research/accident_incident/) offers no bulk CSV/ZIP of airline records (only a single-event ZIP), so FAA data was not used.

## Method
1. `src/pipeline.py` downloads the raw CSV if missing (`data/raw/`), unpivots the two periods into a star schema (`data/processed/DimAirline.csv`, `DimPeriod.csv`, `FactSafety.csv`) and checks that the fact table adds back up to the raw totals.
2. Exposure = ASK per week x 52 x 15 years. Rates are per trillion ASK.
3. It writes `data/processed/stats.json` and renders the PNG previews in `images/`.
4. `src/powerbi/` holds the Power BI kit: Power Query M (`*.pq`), DAX measures (`measures.dax`), theme (`theme.json`) and report spec (`report_spec.json`). The DAX measures match the Python calculations.

## Key findings (from `data/processed/stats.json`)
- The incident rate fell from 6.65 to 3.82 per trillion ASK (-42.6%). Incidents went from 402 to 231.
- The fatal-accident rate fell from 2.017 to 0.612 per trillion ASK (-69.7%). Fatal accidents went from 122 to 37 and fatalities from 6,295 to 3,109.
- Airlines with zero fatal accidents rose from 17 to 32 of 56. 30 of 56 airlines had a lower incident rate in the later period.
- Earlier rates are a weak predictor of later rates: Pearson r = 0.37 for incidents, 0.31 for fatal accidents and 0.00 for fatalities. Fatalities are driven by rare, large events, so they say little about an airline's future risk.

## Reproduce
```bash
pip install pandas matplotlib
python3 src/pipeline.py      # run from this folder; rewrites data/processed/ and images/
```

## Open the generated Power BI Project (PBIP)
`powerbi/AirlineSafety.pbip` with `AirlineSafety.SemanticModel/` (TMDL: tables, relationships, all measures, M partitions) and
`AirlineSafety.Report/` (PBIR: pages and visuals bound to the model, theme applied). `powerbi/AirlineSafety-pbip.zip` is a
downloadable copy that also holds `data/processed/` so the relative path resolves.

**Open `AirlineSafety.pbip` in Power BI Desktop (June 2025 release or later; enable the Power BI Project (.pbip) and
PBIR preview features under File > Options > Preview features if it asks) > Home > Refresh > File > Save as .pbix.**

- The parameter `CsvFolder` defaults to the relative path `..\data\processed\`. If Refresh cannot find the CSVs, use
  Home > Transform data > Edit parameters and paste the absolute folder path, ending in `\`.
- Not generated (set by hand, see `report_spec.json`): conditional formatting on the comparison table (navy if negative, red if positive), trend lines on the scatter plots and the search box on the airline slicer.
- Rebuild or check: `python3 src/build_pbip.py` then `python3 src/check_pbip.py` (needs only the standard library).

**Status: generated to the documented PBIP / TMDL / PBIR formats but NOT opened in Power BI Desktop here.** The
JSON files were validated against Microsoft's published schemas and `check_pbip.py` confirms that every
measure, column, relationship and visual field resolves. The DAX, TMDL and M syntax is unverified, and the
previews in `images/` remain Python-rendered, not Power BI screenshots.

## Or build the .pbix by hand (about 30 minutes, Power BI Desktop on Windows)
1. Copy `data/processed/` to your PC. In Power BI Desktop: Transform data > Manage Parameters > New: `CsvFolder` (Text) = that folder's full path, ending in `\`.
2. For each of `DimAirline.pq`, `DimPeriod.pq` and `FactSafety.pq`: New Source > Blank Query > Advanced Editor, paste the file and name the query after it. Close & Apply.
3. Model view: create the two relationships listed in `report_spec.json` (both one-to-many, single direction). Sort `DimPeriod[Period]` by `StartYear`.
4. On FactSafety, create each measure in `measures.dax` (New measure, paste one line or block at a time).
5. View > Themes > Browse for themes > `theme.json`.
6. Build the four pages in `report_spec.json`, using the PNGs in `images/` as the target layout.
7. Check: Incident Rate per period should show 6.65 and 3.82, and Fatal Accident Rate 2.02 and 0.61.

## File map
```
src/pipeline.py              data -> star schema -> stats -> previews
src/build_pbip.py            generates powerbi/ (PBIP + zip) from the files below
src/check_pbip.py            validates the generated PBIP
powerbi/AirlineSafety.pbip, .SemanticModel/, .Report/, AirlineSafety-pbip.zip   Power BI Project (not opened in Desktop)
src/powerbi/CsvFolder.pq     folder parameter
src/powerbi/Dim*.pq, FactSafety.pq   Power Query M
src/powerbi/measures.dax     DAX measures
src/powerbi/theme.json       report theme
src/powerbi/report_spec.json pages, visuals and fields
data/raw/airline-safety.csv  source extract
data/processed/              star schema CSVs + stats.json
images/                      previews rendered in Python (not Power BI screenshots)
index.html                   case-study page
```

## Limitations
- Power BI Desktop does not run on Linux, so no .pbix was built or opened here. The M, DAX and theme are untested in Power BI. The images are previews rendered in Python, not Power BI screenshots.
- **PBIP not opened in Power BI Desktop.** `powerbi/` follows the documented formats and passes the schema and reference checks, but the DAX/TMDL/M syntax is unverified; relative-path resolution of the CSV parameter is also untested.
- ASK is a single 2014-era weekly figure applied to both 15-year periods. Airlines that grew fast get overstated exposure in 1985-1999, which makes their earlier rates look better than they were.
- Airline mergers are grouped as in the source (for example "United / Continental"), so periods may cover different companies.
- 56 airlines and two periods are a small sample. The correlations are descriptive, not tests of significance.
- The definition of "incident" comes from the Aviation Safety Network and is not the same as FAA or ICAO reporting definitions.
