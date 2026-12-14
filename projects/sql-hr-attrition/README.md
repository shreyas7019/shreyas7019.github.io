# Employee Attrition: an SQL-first analysis

**Category:** Data Analysis · **Tools:** SQL (SQLite), Python (pandas, matplotlib, scikit-learn)

## The question
In this workforce, who leaves, and which factors are most strongly associated with leaving?
The analysis is done mainly in SQL: data quality checks, segment rates, window functions and CTEs.
A short logistic regression in Python then checks which factors still matter when the others are held constant.

## Data
- **Dataset:** IBM HR Analytics Employee Attrition & Performance. It has 1,470 rows and 35 columns.
- **Important:** this is a **fictional dataset created by IBM data scientists**. It does not describe real employees or a real company. The findings describe the dataset, not any real organisation.
- **Source (exact file used):** https://raw.githubusercontent.com/IBM/employee-attrition-aif360/master/data/emp_attrition.csv
  (from the IBM repository https://github.com/IBM/employee-attrition-aif360)
- **License:** that repository is released under the Apache License 2.0. A copy of the CSV is in `data/raw/`.

## Method
1. `src/run_sql.py` loads the CSV into a SQLite database (`data/hr_attrition.sqlite`, table `employees`).
   It then runs every query in `src/sql/*.sql` and writes each result to `data/processed/<name>.csv`.
   Each query is marked with a `-- name:` comment. Finally it renders the charts.
2. SQL files:
   - `01_data_quality.sql`: row count, duplicate IDs, nulls, label values, constant columns, and cross-field tenure and age rules.
   - `02_segment_rates.sql`: attrition rate across 11 dimensions, computed in one CTE + `UNION ALL` unpivot.
   - `03_window_functions.sql`: `RANK()` and `SUM() OVER ()` for job roles, `NTILE(4) OVER (PARTITION BY JobLevel)` to compare pay with peers at the same level, and a running `SUM() OVER (ORDER BY ...)` over tenure.
   - `04_risk_profiles.sql`: chained CTEs that build six yes/no risk flags per employee, using a median income per role computed with window functions. It then gives attrition by flag count and the lift of each flag.
3. `src/driver_model.py` fits a logistic regression with standardized numeric columns, one-hot categoricals and balanced class weights.
   It uses a stratified 75/25 train/test split and 5-fold CV on the training set.
   It reports ROC AUC, PR AUC, precision and recall, compared with simple baselines.

## Key findings (all from `data/processed/`)
- **Data quality:** 1,470 rows, 1,470 unique IDs, no nulls, and 0 violations of the 6 consistency rules.
  `EmployeeCount`, `Over18` and `StandardHours` each have a single value, so they were dropped from the model.
- **Overall attrition:** 237 of 1,470 employees left (16.1%).
- **Overtime:** 30.5% of employees who work overtime left, against 10.4% of those who don't.
- **Age, tenure and seniority:** 39.2% of 18-24 year-olds left, as did 34.9% of people with less than 2 years' tenure and 26.3% of Job Level 1.
  In the snapshot, 31.6% of all leavers had 0-1 years at the company, and 68.4% had 5 years or fewer.
- **Job role:** Sales Representatives had the highest rate (39.8%). Laboratory Technicians had the most leavers: 62, or 26.2% of all leavers.
- **Pay compared with peers:** the best-paid quarter within each job level left at 11.8%. The other three quarters ranged from 16.1% to 19.0%, so the pattern is not a clean gradient.
- **Stacked risk flags:** attrition was 5.6% for employees with 0 of 6 flags, 32.5% with 4, 56.2% with 5 and 84.6% with 6 (n=13).
- **Logistic regression (test set, n=368):**
  - ROC AUC 0.81, with 5-fold CV AUC 0.837 ± 0.047.
  - PR AUC 0.555, against a no-skill baseline of 0.16.
  - At a 0.5 threshold: precision 0.386, recall 0.661, accuracy 0.777. That accuracy is *below* the 0.84 you would get by always predicting "stays", which is why accuracy is not the headline metric.
  - Strongest positive associations: overtime (odds ratio 5.11), Laboratory Technician (4.91, compared with Healthcare Representative), frequent travel (4.67, compared with Non-Travel) and single (2.52, compared with Divorced).

## Reproduce
```bash
cd projects/sql-hr-attrition
pip install pandas matplotlib scikit-learn
python3 src/run_sql.py        # builds SQLite DB, runs SQL, writes CSVs + 6 charts
python3 src/driver_model.py   # model metrics/coefficients + model_drivers.png
```
`run_sql.py` downloads the CSV from the URL above if `data/raw/emp_attrition.csv` is missing.
You can query the database yourself with `sqlite3 data/hr_attrition.sqlite`.

## File map
```
src/sql/01_data_quality.sql      data quality checks
src/sql/02_segment_rates.sql     overall + segment attrition rates
src/sql/03_window_functions.sql  RANK, NTILE, running totals
src/sql/04_risk_profiles.sql     CTE risk flags, median via windows
src/run_sql.py                   load -> run SQL -> CSV -> charts
src/driver_model.py              logistic regression driver analysis
data/raw/emp_attrition.csv       source data (IBM, Apache-2.0)
data/hr_attrition.sqlite         generated SQLite database
data/processed/*.csv, *.json     every query result + model outputs
images/*.png                     charts (cover.png is 1200x675)
index.html                       case-study page
```

## Limitations
- **The data is fictional.** It was generated by IBM for teaching, so the patterns may not hold in any real workforce.
- **This is one snapshot, not a time series.** Tenure is measured at the time of the snapshot, so the tenure curve is cross-sectional and is not a cohort survival curve.
- **The risk flags are not validated out of sample.** They were chosen after looking at the segment rates in the same data, so the flag-count chart is descriptive. The top group has only 13 people.
- **The model shows associations, not causes.** Several inputs are strongly correlated with each other, for example JobLevel, MonthlyIncome, TotalWorkingYears and Age. Individual coefficients can shift or flip sign because of this; JobLevel's positive coefficient is an example.
- **The model is not tuned.** It uses the default L2 regularisation and one random split. With 368 test rows, the test metrics are noisy; the CV standard deviation is 0.047.
- **NTILE splits ties arbitrarily.** It splits equal incomes at quartile boundaries in an arbitrary order.
