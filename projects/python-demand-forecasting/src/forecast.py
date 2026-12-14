"""Hourly bike-rental demand: EDA, time-based split, baselines vs gradient boosting.

Run:  python src/forecast.py   (after src/download_data.py)
Writes data/processed/*.csv and images/*.png. The notebook calls the same functions.
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.inspection import permutation_importance
from statsmodels.tsa.seasonal import STL

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "hour.csv"
PROC = ROOT / "data" / "processed"
IMG = ROOT / "images"

SPLIT = pd.Timestamp("2012-09-01")  # train: 2011-01-01..2012-08-31, test: 2012-09-01..2012-12-31
NAVY, AMBER, AMBER_DK, GRAY, PAPER, INK = "#13294b", "#f2b632", "#b7800a", "#8a94a3", "#f6f4ef", "#0f1b2d"
CAL = ["hr", "weekday", "workingday", "holiday", "mnth", "season", "yr"]
WEATHER = ["weathersit", "temp", "atemp", "hum", "windspeed"]
LAGS = ["lag_24", "lag_168"]
FEATURES = {"GBM: calendar + lags": CAL + LAGS, "GBM: calendar + lags + weather": CAL + LAGS + WEATHER}

plt.rcParams.update({
    "figure.facecolor": PAPER, "axes.facecolor": PAPER, "savefig.facecolor": PAPER,
    "axes.edgecolor": "#c9c3b5", "axes.labelcolor": INK, "text.color": INK,
    "xtick.color": "#4a586b", "ytick.color": "#4a586b", "font.size": 11,
    "axes.titlesize": 14, "axes.titleweight": "bold", "axes.titlelocation": "left",
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": "#e4dfd3", "grid.linewidth": 0.8,
})


def load():
    """Hourly frame on a complete hourly index; hours absent from the source have NaN cnt."""
    df = pd.read_csv(RAW, parse_dates=["dteday"])
    df.index = df["dteday"] + pd.to_timedelta(df["hr"], unit="h")
    full = pd.date_range(df.index.min(), df.index.max(), freq="h")
    out = df.reindex(full)
    out["observed"] = out["cnt"].notna()
    # lags are taken on the full clock, so a missing hour gives NaN, never the wrong hour's value
    out["lag_24"] = out["cnt"].shift(24)
    out["lag_168"] = out["cnt"].shift(168)
    return out


def split(df):
    d = df[df["observed"]].dropna(subset=LAGS)  # first week has no lag_168; rows next to gaps lack lags
    return d[d.index < SPLIT], d[d.index >= SPLIT]


def metrics(y, p):
    e = np.asarray(y) - np.asarray(p)
    return {"MAE": np.mean(np.abs(e)), "RMSE": np.sqrt(np.mean(e ** 2)),
            "WAPE_%": 100 * np.abs(e).sum() / np.abs(y).sum()}


def fit_models(train, test):
    preds = {"Baseline: same hour last week": test["lag_168"],
             "Baseline: same hour yesterday": test["lag_24"]}
    models = {}
    for name, cols in FEATURES.items():
        m = HistGradientBoostingRegressor(loss="poisson", max_iter=500, learning_rate=0.05,
                                          categorical_features=[c in ("weathersit", "season") for c in cols],
                                          random_state=0)
        m.fit(train[cols], train["cnt"])
        preds[name] = pd.Series(m.predict(test[cols]), index=test.index)
        models[name] = m
    table = pd.DataFrame({k: metrics(test["cnt"], v) for k, v in preds.items()}).T.round(1)
    return table, pd.DataFrame(preds), models


def importance(model, test, cols):
    r = permutation_importance(model, test[cols], test["cnt"], scoring="neg_mean_absolute_error",
                               n_repeats=5, random_state=0)
    return (pd.DataFrame({"feature": cols, "mae_increase": r.importances_mean, "std": r.importances_std})
            .sort_values("mae_increase", ascending=False).round(2))


def daily(df):
    d = df["cnt"].resample("D").sum(min_count=1).to_frame("rentals")
    d["rolling_28d"] = d["rentals"].rolling(28, center=True, min_periods=14).mean()
    return d


# ---------- figures ----------
def fig_heatmap(df):
    t = df[df["observed"]].pivot_table(index="weekday", columns="hr", values="cnt", aggfunc="mean")
    t = t.reindex([1, 2, 3, 4, 5, 6, 0])
    fig, ax = plt.subplots(figsize=(10, 4.2))
    im = ax.imshow(t.values, aspect="auto", cmap="Blues")
    ax.set_yticks(range(7), ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"])
    ax.set_xticks(range(0, 24, 2), [f"{h:02d}" for h in range(0, 24, 2)])
    ax.set_xlabel("Hour of day"); ax.grid(False)
    ax.set_title("Weekday commute peaks at 08:00 and 17:00-18:00; weekends peak midday")
    fig.colorbar(im, ax=ax, label="Mean rentals per hour", shrink=0.9)
    fig.tight_layout()
    return fig


def fig_daily(d):
    fig, ax = plt.subplots(figsize=(10, 4.2))
    ax.plot(d.index, d["rentals"], color=GRAY, lw=0.8, alpha=0.7, label="Daily rentals")
    ax.plot(d.index, d["rolling_28d"], color=NAVY, lw=2.2, label="28-day mean")
    ax.axvspan(SPLIT, d.index.max(), color=AMBER, alpha=0.18, lw=0)
    ax.text(SPLIT + pd.Timedelta(days=5), ax.get_ylim()[1] * 0.95, "Test period", va="top", fontweight="bold")
    ax.set_ylabel("Rentals per day"); ax.legend(loc="upper left", frameon=False)
    ax.set_title("Demand grows year over year and dips every winter")
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
    fig.tight_layout()
    return fig


def fig_stl(d):
    s = d["rentals"].interpolate()  # STL needs a gap-free series; a few days are interpolated
    res = STL(s, period=7, robust=True).fit()
    fig, axes = plt.subplots(3, 1, figsize=(10, 6.5), sharex=True)
    for ax, comp, label in zip(axes, [res.trend, res.seasonal, res.resid],
                               ["Trend", "Weekly component", "Residual"]):
        ax.plot(comp.index, comp, color=NAVY if label != "Residual" else GRAY, lw=1.2)
        ax.set_ylabel(label)
    axes[0].set_title("STL decomposition of daily rentals (weekly period)")
    axes[2].xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
    fig.tight_layout()
    return fig, res


def fig_metrics(table):
    t = table.sort_values("MAE")
    fig, ax = plt.subplots(figsize=(10, 3.8))
    colors = [NAVY if n.startswith("GBM") else GRAY for n in t.index]
    ax.barh(t.index, t["MAE"], color=colors, height=0.6)
    for i, v in enumerate(t["MAE"]):
        ax.text(v + 1.5, i, f"{v:.1f}", va="center")
    ax.invert_yaxis(); ax.grid(axis="y", visible=False)
    ax.set_xlabel("Mean absolute error, rentals per hour (test: Sep-Dec 2012)")
    ax.set_title("Gradient boosting vs naive baselines on the held-out months")
    fig.tight_layout()
    return fig


def fig_importance(imp):
    t = imp.head(12).iloc[::-1]
    fig, ax = plt.subplots(figsize=(10, 4.6))
    ax.barh(t["feature"], t["mae_increase"], xerr=t["std"], color=NAVY, height=0.6,
            error_kw={"ecolor": GRAY, "lw": 1})
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("Increase in test MAE when the feature is shuffled")
    ax.set_title("Permutation importance (best model)")
    fig.tight_layout()
    return fig


def fig_forecast(test, preds, best, mae, cover=False):
    start = pd.Timestamp("2012-10-08")  # Mon; a representative two weeks of the test set
    w = slice(start, start + pd.Timedelta(days=14) - pd.Timedelta(hours=1))
    fig, ax = plt.subplots(figsize=(12, 6.75) if cover else (10, 4.4), dpi=100)
    ax.plot(test.loc[w].index, test.loc[w, "cnt"], color=NAVY, lw=1.8, label="Actual")
    ax.plot(preds.loc[w].index, preds.loc[w, best], color=AMBER_DK, lw=1.8, ls="--", label="Forecast")
    ax.set_ylabel("Rentals per hour")
    ax.legend(loc="upper left", frameon=False, ncol=2, fontsize=13 if cover else 11)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%a %d %b"))
    if cover:
        fig.suptitle("Forecasting hourly bike-rental demand", x=0.06, ha="left",
                     fontsize=26, fontweight="bold", color=NAVY, y=0.96)
        ax.set_title(f"Held-out test, 8-21 Oct 2012 · gradient boosting MAE {mae:.0f} rentals/hour "
                     "over Sep-Dec 2012", fontsize=14, fontweight="normal", color="#4a586b")
        fig.subplots_adjust(left=0.07, right=0.97, top=0.82, bottom=0.1)
    else:
        ax.set_title("Two held-out weeks: actual vs forecast")
        fig.tight_layout()
    return fig


def save(fig, name, cover=False):
    fig.savefig(IMG / name, dpi=100 if cover else 110)
    plt.close(fig)


def main():
    PROC.mkdir(parents=True, exist_ok=True); IMG.mkdir(parents=True, exist_ok=True)
    df = load()
    print(f"hours in range: {len(df)}, observed: {int(df['observed'].sum())}, missing: {int((~df['observed']).sum())}")
    train, test = split(df)
    print(f"train rows: {len(train)} ({train.index.min():%Y-%m-%d}..{train.index.max():%Y-%m-%d}), "
          f"test rows: {len(test)} ({test.index.min():%Y-%m-%d}..{test.index.max():%Y-%m-%d})")

    d = daily(df)
    d.to_csv(PROC / "daily_rentals.csv", index_label="date")
    save(fig_heatmap(df), "seasonality_heatmap.png")
    save(fig_daily(d), "daily_trend.png")
    f, stl = fig_stl(d)
    save(f, "stl_decomposition.png")
    amp = stl.seasonal.groupby(stl.seasonal.index.dayofweek).mean()
    print("mean weekly STL component by weekday (Mon=0):", amp.round(0).to_dict())

    table, preds, models = fit_models(train, test)
    table.to_csv(PROC / "metrics.csv", index_label="method")
    print(table.to_string())
    best = table["MAE"].idxmin()
    imp = importance(models[best], test, FEATURES[best])
    imp.to_csv(PROC / "feature_importance.csv", index=False)
    print(imp.to_string(index=False))
    out = test[["cnt"]].join(preds.round(1))
    out.to_csv(PROC / "test_predictions.csv", index_label="datetime")
    monthly = out.groupby(out.index.to_period("M")).apply(lambda g: np.mean(np.abs(g["cnt"] - g[best]))).round(1)
    print("best-model MAE by test month:", monthly.to_dict())

    save(fig_metrics(table), "model_comparison.png")
    save(fig_importance(imp), "feature_importance.png")
    save(fig_forecast(test, preds, best, table.loc[best, "MAE"]), "forecast_vs_actual.png")
    save(fig_forecast(test, preds, best, table.loc[best, "MAE"], cover=True), "cover.png", cover=True)
    return table, imp


if __name__ == "__main__":
    t, _ = main()
    assert t.filter(like="GBM", axis=0)["MAE"].min() < t.filter(like="Baseline", axis=0)["MAE"].min(), \
        "model did not beat the naive baselines"
