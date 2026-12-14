"""Logistic-regression driver analysis on the SQLite table built by run_sql.py.

Goal: which factors are most associated with attrition, holding the others
fixed, and how well does a simple linear model separate leavers from stayers?
Usage (after run_sql.py):  python3 src/driver_model.py
"""
import json
import sqlite3

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (average_precision_score, confusion_matrix,
                             precision_score, recall_score, roc_auc_score)
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from run_sql import AMBER, DB, IMG, INK, MUTED, NAVY, OUT, PAPER, GRID, save

SEED = 42

df = pd.read_sql_query("SELECT * FROM employees", sqlite3.connect(DB))
y = (df.pop("Attrition") == "Yes").astype(int)
# Constant columns (see dq_constant_columns.csv) and the row ID carry no signal.
X = df.drop(columns=["EmployeeCount", "Over18", "StandardHours", "EmployeeNumber"])
cat_cols = X.select_dtypes(exclude="number").columns.tolist()
num_cols = [c for c in X.columns if c not in cat_cols]

model = Pipeline([
    ("prep", ColumnTransformer([
        ("num", StandardScaler(), num_cols),  # coefficients become "per 1 SD"
        ("cat", OneHotEncoder(drop="first"), cat_cols),
    ])),
    # Balanced weights so the 16% minority class is not ignored at threshold 0.5.
    ("lr", LogisticRegression(max_iter=2000, class_weight="balanced")),
])

X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.25, stratify=y, random_state=SEED)
cv_auc = cross_val_score(model, X_tr, y_tr, scoring="roc_auc",
                         cv=StratifiedKFold(5, shuffle=True, random_state=SEED))
model.fit(X_tr, y_tr)
p = model.predict_proba(X_te)[:, 1]
pred = (p >= 0.5).astype(int)
tn, fp, fn, tp = confusion_matrix(y_te, pred).ravel()

metrics = {
    "n_train": int(len(y_tr)), "n_test": int(len(y_te)),
    "test_leaver_rate_pct": round(100 * y_te.mean(), 1),
    "cv5_roc_auc_mean": round(cv_auc.mean(), 3), "cv5_roc_auc_sd": round(cv_auc.std(), 3),
    "test_roc_auc": round(roc_auc_score(y_te, p), 3),
    "test_pr_auc": round(average_precision_score(y_te, p), 3),
    "pr_auc_no_skill_baseline": round(y_te.mean(), 3),
    "threshold": 0.5,
    "test_precision": round(precision_score(y_te, pred), 3),
    "test_recall": round(recall_score(y_te, pred), 3),
    "test_accuracy": round((tp + tn) / len(y_te), 3),
    "accuracy_if_always_predict_stay": round(1 - y_te.mean(), 3),
    "confusion_matrix": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)},
}
assert tn + fp + fn + tp == len(y_te)
(OUT / "model_metrics.json").write_text(json.dumps(metrics, indent=2))
print(json.dumps(metrics, indent=2))

names = model.named_steps["prep"].get_feature_names_out()
coefs = pd.DataFrame({
    "feature": [n.split("__", 1)[1] for n in names],
    "coef": model.named_steps["lr"].coef_[0],
})
coefs["odds_ratio"] = np.exp(coefs.coef).round(2)
coefs["coef"] = coefs.coef.round(3)
coefs = coefs.reindex(coefs.coef.abs().sort_values(ascending=False).index)
coefs.to_csv(OUT / "model_coefficients.csv", index=False)
print(coefs.head(12).to_string(index=False))

# Chart: top 14 drivers as odds ratios on a log scale (1 = no effect).
top = coefs.head(14).iloc[::-1]
fig, ax = plt.subplots(figsize=(11, 6.8))
colors = [AMBER if c > 0 else NAVY for c in top.coef]
ax.barh(top.feature.str.replace("_", ": ", n=1).str.replace("_", " "), top.coef, color=colors, height=0.68, edgecolor=PAPER, linewidth=2)
for yy, (c, o) in enumerate(zip(top.coef, top.odds_ratio)):
    ax.text(c + (0.04 if c > 0 else -0.04), yy, f"OR {o:.2f}", va="center",
            ha="left" if c > 0 else "right", color=INK, fontsize=10)
ax.axvline(0, color=MUTED, lw=1)
lim = top.coef.abs().max() * 1.35
ax.set_xlim(-lim, lim)
ax.xaxis.grid(True, color=GRID, lw=0.8)
ax.set_axisbelow(True)
ax.set_xlabel("Log-odds coefficient (numeric = per 1 SD; category = vs. reference level)")
ax.set_title("Logistic regression: strongest associations with leaving")
ax.text(-0.25, -0.2, f"Amber raises, navy lowers the odds of leaving. Test ROC AUC "
        f"{metrics['test_roc_auc']}, PR AUC {metrics['test_pr_auc']} "
        f"(no-skill {metrics['pr_auc_no_skill_baseline']}).\nAssociations, not causes. Reference levels: "
        "Non-Travel, Healthcare Representative, Divorced, HR education field.",
        transform=ax.transAxes, color=MUTED, fontsize=10)
fig.tight_layout()
save(fig, "model_drivers.png")
