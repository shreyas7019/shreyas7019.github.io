# Forecasting Hourly Bike-Rental Demand

Exploratory analysis and an hourly demand forecast for Capital Bikeshare (Washington D.C.), built in
Python with pandas, matplotlib, statsmodels and scikit-learn.

## The question

How many bikes will be rented in each hour? How much better than a naive "same hour last week" rule
can a simple model do on months it has never seen? Which factors drive the forecast?

## Data

- **Dataset:** UCI Bike Sharing Dataset, hourly file (`hour.csv`, 17,379 rows, 1 Jan 2011 to 31 Dec 2012).
  Fanaee-T, H. & Gama, J. (2013), "Event labeling combining ensemble detectors and background knowledge",
  *Progress in Artificial Intelligence*. Source data from Capital Bikeshare's public trip history.
- **Download URL used (GitHub mirror):**
  https://raw.githubusercontent.com/udacity/deep-learning-v2-pytorch/master/project-bikesharing/Bike-Sharing-Dataset/hour.csv
- **Original home:** https://archive.ics.uci.edu/dataset/275/bike+sharing+dataset
- **License:** CC BY 4.0, as listed by the UCI Machine Learning Repository. The UCI page could not be
  reached from the build environment, so the license was not re-checked there.
- Weather columns (`temp`, `atemp`, `hum`, `windspeed`) are already normalised to 0-1 by the dataset authors.

## Method

1. **Clean clock.** The data is placed on a complete hourly index (17,544 hours). 165 hours are absent
   from the source (76 days are affected; the largest gaps are 29-30 Oct 2012, Hurricane Sandy, and late
   Jan 2011). They stay missing and are never filled with another hour's value.
2. **EDA.** Mean rentals by hour x weekday, daily totals with a 28-day mean, and an STL decomposition
   (statsmodels, weekly period) of daily totals.
3. **Split by time, no shuffling.** Train: 8 Jan 2011 to 31 Aug 2012 (14,129 hours). Test: 1 Sep to
   31 Dec 2012 (2,821 hours). The first week is dropped because it has no 168-hour lag.
4. **Baselines.** "Same hour last week" (lag 168 h) and "same hour yesterday" (lag 24 h).
5. **Models.** `HistGradientBoostingRegressor` with Poisson loss, in two versions:
   calendar + lag features (hour, weekday, working day, holiday, month, season, year, lag 24 h, lag 168 h),
   and the same plus weather (weather situation, temperature, feels-like temperature, humidity, wind).
6. **Metrics on the test months only:** MAE, RMSE and WAPE (sum of absolute errors / sum of actuals).
   MAPE is not used because many night hours have single-digit counts.
7. **Feature importance:** permutation importance on the test set (increase in MAE, 5 repeats).

## Key findings

All numbers below are printed by `src/forecast.py` and stored in `data/processed/`.

| Method (test: Sep-Dec 2012) | MAE | RMSE | WAPE |
|---|---:|---:|---:|
| Baseline: same hour last week | 67.5 | 114.0 | 27.9% |
| Baseline: same hour yesterday | 79.2 | 132.5 | 32.7% |
| GBM: calendar + lags | 53.5 | 84.5 | 22.1% |
| GBM: calendar + lags + weather | **41.0** | **64.9** | **16.9%** |

- The best model cuts MAE from 67.5 to 41.0 rentals per hour against the best naive rule, a 39% reduction.
  Without weather the gain is smaller (67.5 to 53.5, 21%).
- Monthly MAE of the best model on the test set: Sep 38.2, Oct 46.3, Nov 41.2, Dec 38.8.
- **Hour of day matters most** (shuffling it adds 62.9 to MAE), then last week's count (38.9),
  yesterday's count (17.9) and the working-day flag (17.8). Temperature (11.8) and humidity (8.9) are the
  strongest weather signals. `yr` scores 0 because every test hour is in 2012.
- Weekdays show two commute peaks (08:00 and 17:00-18:00); weekends have one broad midday peak.
- In the STL weekly component, Sunday is the lowest day (-236 rentals vs the trend) and Friday the highest (+158).
- The worst test days for the model are 2 Oct, Thanksgiving (22 Nov), Christmas Day and the day after
  Thanksgiving: holidays are rare in two years of training data.

## Reproduce

From this folder (`projects/python-demand-forecasting/`), Python 3.11+:

```bash
pip install -r requirements.txt
python src/download_data.py     # fetches data/raw/hour.csv (already included)
python src/forecast.py          # EDA, models, metrics -> data/processed/*.csv, images/*.png
python src/build_notebook.py    # rebuilds and executes notebooks/demand_forecasting.ipynb
```

`forecast.py` ends with a check that the best model beats both baselines. Runtime is about 10 seconds.

## Files

| Path | What it is |
|---|---|
| `src/download_data.py` | Downloads the hourly CSV and checks the row count |
| `src/forecast.py` | Loading, features, split, baselines, models, metrics, all figures |
| `src/build_notebook.py` | Builds and executes the notebook from the same functions |
| `notebooks/demand_forecasting.ipynb` | Executed notebook with outputs |
| `data/raw/hour.csv` | Raw hourly data (UCI Bike Sharing) |
| `data/processed/daily_rentals.csv` | Daily totals and 28-day centred mean |
| `data/processed/metrics.csv` | Test metrics for every method |
| `data/processed/feature_importance.csv` | Permutation importance of the best model |
| `data/processed/test_predictions.csv` | Hourly actuals and every method's forecast for the test period |
| `images/` | All charts (`cover.png` is 1200x675) |
| `index.html` | Case-study page for the portfolio |

## Limitations

- **Weather is the observed weather, not a forecast.** The weather model uses the actual conditions of
  each hour. In live use you would only have a weather forecast, so real error would be higher than 41.0;
  the calendar + lags model (MAE 53.5) is the fairer lower bound for a forecast made a day ahead.
- One split, one test window (four autumn/winter months). No rolling-origin backtest, so the numbers
  may not hold for spring or summer, or for later years.
- Hyperparameters were set once by hand and not tuned; no prediction intervals are given.
- Two years of data: one example each of most holidays, so holiday behaviour is learned poorly.
- Daily totals on days with missing hours (e.g. Hurricane Sandy) are partial sums; the STL plot
  interpolates them. Hours with missing lags are left out of both training and test scoring.
- The data is from 2011-2012 for one city; demand patterns have changed since (e-bikes, the pandemic).
