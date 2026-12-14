-- 01_data_quality.sql
-- Data quality checks on the raw `employees` table before any analysis.
-- Each block starts with "-- name: <output>"; run_sql.py saves each result to
-- data/processed/<output>.csv.

-- name: dq_overview
-- One row: volume, key uniqueness, missing values in the columns we analyse,
-- and the target label's allowed values.
SELECT
    COUNT(*)                                            AS row_count,
    COUNT(DISTINCT EmployeeNumber)                      AS distinct_employee_ids,
    COUNT(*) - COUNT(DISTINCT EmployeeNumber)           AS duplicate_ids,
    SUM(Attrition IS NULL)                              AS null_attrition,
    SUM(Attrition NOT IN ('Yes', 'No'))                 AS invalid_attrition_values,
    SUM(Age IS NULL) + SUM(MonthlyIncome IS NULL)
      + SUM(JobRole IS NULL) + SUM(Department IS NULL)
      + SUM(OverTime IS NULL) + SUM(YearsAtCompany IS NULL) AS nulls_in_key_columns,
    MIN(Age)                                            AS min_age,
    MAX(Age)                                            AS max_age,
    MIN(MonthlyIncome)                                  AS min_monthly_income,
    MAX(MonthlyIncome)                                  AS max_monthly_income
FROM employees;

-- name: dq_constant_columns
-- Columns with a single value carry no information and are dropped from the model.
SELECT 'EmployeeCount' AS column_name, COUNT(DISTINCT EmployeeCount) AS distinct_values,
       MIN(EmployeeCount) AS only_value FROM employees
UNION ALL
SELECT 'Over18', COUNT(DISTINCT Over18), MIN(Over18) FROM employees
UNION ALL
SELECT 'StandardHours', COUNT(DISTINCT StandardHours), MIN(StandardHours) FROM employees;

-- name: dq_logic_checks
-- Cross-field consistency rules: a row violating any of these would suggest
-- bad data. Zero violations means the tenure fields agree with each other.
SELECT 'YearsAtCompany > TotalWorkingYears' AS rule,
       SUM(YearsAtCompany > TotalWorkingYears) AS violations FROM employees
UNION ALL
SELECT 'YearsInCurrentRole > YearsAtCompany',
       SUM(YearsInCurrentRole > YearsAtCompany) FROM employees
UNION ALL
SELECT 'YearsWithCurrManager > YearsAtCompany',
       SUM(YearsWithCurrManager > YearsAtCompany) FROM employees
UNION ALL
SELECT 'YearsSinceLastPromotion > YearsAtCompany',
       SUM(YearsSinceLastPromotion > YearsAtCompany) FROM employees
UNION ALL
-- Started working before age 14: implausible for a corporate HR record.
SELECT 'Age - TotalWorkingYears < 14',
       SUM(Age - TotalWorkingYears < 14) FROM employees
UNION ALL
SELECT 'Satisfaction scores outside 1-4',
       SUM(EnvironmentSatisfaction NOT BETWEEN 1 AND 4
           OR JobSatisfaction NOT BETWEEN 1 AND 4
           OR RelationshipSatisfaction NOT BETWEEN 1 AND 4
           OR WorkLifeBalance NOT BETWEEN 1 AND 4) FROM employees;
