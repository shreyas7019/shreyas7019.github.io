"""Build notebooks/demand_forecasting.ipynb from the functions in forecast.py and execute it."""
from pathlib import Path
import nbformat as nbf
from nbconvert.preprocessors import ExecutePreprocessor

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "notebooks" / "demand_forecasting.ipynb"
md, code = nbf.v4.new_markdown_cell, nbf.v4.new_code_cell

cells = [
    md("# Forecasting hourly bike-rental demand\n\n"
       "UCI Bike Sharing dataset (Capital Bikeshare, Washington D.C., 2011-2012), hourly counts. "
       "Question: how much better than a naive rule can a simple model forecast hourly rentals, "
       "and what drives the demand? All logic lives in `src/forecast.py`; this notebook walks through it."),
    code("import sys; sys.path.insert(0, '../src')\n"
         "import pandas as pd, numpy as np\n"
         "import forecast as fc\n"
         "%matplotlib inline\n"
         "fc.plt.rcParams['figure.dpi'] = 80  # keep the notebook file small"),
    md("## 1. Load and check the data\nThe file is put on a complete hourly clock so that lags are "
       "true calendar lags. Hours missing from the source stay NaN."),
    code("df = fc.load()\n"
         "print('hours in range:', len(df), '| observed:', int(df.observed.sum()), '| missing:', int((~df.observed).sum()))\n"
         "df.loc[df.observed, ['cnt','casual','registered','temp','hum','windspeed']].describe().round(2)"),
    code("missing = df.loc[~df.observed].index.normalize().value_counts().sort_index()\n"
         "print('days with missing hours:', len(missing))\nmissing.sort_values(ascending=False).head(8)"),
    md("## 2. Seasonality\nDaily pattern by weekday, long-run trend, and a weekly STL decomposition."),
    code("fc.fig_heatmap(df);"),
    code("d = fc.daily(df)\nfc.fig_daily(d);"),
    code("fig, stl = fc.fig_stl(d)\n"
         "stl.seasonal.groupby(stl.seasonal.index.day_name()).mean().round(0).sort_values()"),
    md("## 3. Time-based split\nTrain on 2011-01-08 to 2012-08-31, test on 2012-09-01 to 2012-12-31. "
       "No shuffling: the model never sees a test hour during training. Lags are 24 h and 168 h, "
       "so every feature is known at least a day ahead."),
    code("train, test = fc.split(df)\nprint(len(train), 'train rows |', len(test), 'test rows')"),
    md("## 4. Baselines vs gradient boosting\nBaselines: same hour last week, same hour yesterday. "
       "Models: HistGradientBoosting (Poisson loss) with calendar + lag features, and the same plus "
       "observed weather. Metrics on the test months only."),
    code("table, preds, models = fc.fit_models(train, test)\ntable"),
    code("best = table['MAE'].idxmin()\n"
         "err = (test['cnt'] - preds[best]).abs()\n"
         "err.groupby(err.index.to_period('M')).mean().round(1).rename('MAE by month')"),
    code("fc.fig_metrics(table);"),
    code("fc.fig_forecast(test, preds, best, table.loc[best, 'MAE']);"),
    md("## 5. What drives the forecast\nPermutation importance on the test set: how much MAE rises "
       "when one feature is shuffled. `yr` scores zero because the whole test set is 2012."),
    code("imp = fc.importance(models[best], test, fc.FEATURES[best])\nfc.fig_importance(imp)\nimp"),
    md("## 6. Largest misses\nDays with the highest mean absolute error in the test period. "
       "Holidays and the days around them are hard: they are rare in two years of training data."),
    code("err.resample('D').mean().sort_values(ascending=False).head(5).round(1)"),
]

nb = nbf.v4.new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"}})
ExecutePreprocessor(timeout=600, kernel_name="python3").preprocess(nb, {"metadata": {"path": str(OUT.parent)}})
OUT.parent.mkdir(exist_ok=True)
nbf.write(nb, OUT)
print("wrote", OUT)
