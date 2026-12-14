#!/usr/bin/env bash
# Download the full OWID + region source files into data/raw/cache (not kept; ~25 MB).
set -euo pipefail
cd "$(dirname "$0")/../data/raw" && mkdir -p cache && cd cache
curl -sSfLO https://raw.githubusercontent.com/owid/co2-data/master/owid-co2-data.csv
curl -sSfLO https://raw.githubusercontent.com/owid/energy-data/master/owid-energy-data.csv
curl -sSfL -o iso3166-regions.csv https://raw.githubusercontent.com/lukes/ISO-3166-Countries-with-Regional-Codes/master/all/all.csv
ls -l
