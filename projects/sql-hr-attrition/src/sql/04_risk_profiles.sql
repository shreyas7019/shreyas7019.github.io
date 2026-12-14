-- 04_risk_profiles.sql
-- Chained CTEs: build per-employee risk flags, then count how many flags each
-- person has and see how attrition climbs with the count.
-- The flags are simple, readable rules picked from the segment results in 02/03;
-- they are descriptive, not a validated scoring model.

-- name: risk_flag_rates
WITH role_pay AS (
    -- Median monthly income per job role. SQLite has no MEDIAN(), so use
    -- ROW_NUMBER / COUNT windows and average the middle one or two rows.
    SELECT JobRole, AVG(MonthlyIncome) AS role_median_income
    FROM (
        SELECT JobRole, MonthlyIncome,
               ROW_NUMBER() OVER (PARTITION BY JobRole ORDER BY MonthlyIncome) AS rn,
               COUNT(*)     OVER (PARTITION BY JobRole)                        AS n
        FROM employees
    )
    WHERE rn IN ((n + 1) / 2, (n + 2) / 2)
    GROUP BY JobRole
),
flags AS (
    SELECT e.EmployeeNumber,
           e.Attrition = 'Yes'                                  AS left_flag,
           (e.OverTime = 'Yes')                                 AS f_overtime,
           (e.MaritalStatus = 'Single')                         AS f_single,
           (e.JobLevel = 1)                                     AS f_entry_level,
           (e.MonthlyIncome < p.role_median_income)             AS f_below_role_median_pay,
           (e.JobSatisfaction = 1 OR e.EnvironmentSatisfaction = 1) AS f_low_satisfaction,
           (e.StockOptionLevel = 0)                             AS f_no_stock_options
    FROM employees e
    JOIN role_pay p USING (JobRole)
),
scored AS (
    SELECT *,
           f_overtime + f_single + f_entry_level + f_below_role_median_pay
             + f_low_satisfaction + f_no_stock_options AS flag_count
    FROM flags
)
SELECT flag_count,
       COUNT(*)                                AS headcount,
       SUM(left_flag)                          AS leavers,
       ROUND(AVG(left_flag) * 100, 1)          AS attrition_pct,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS share_of_workforce_pct
FROM scored
GROUP BY flag_count
ORDER BY flag_count;

-- name: risk_flag_lift
-- Each flag on its own: attrition with vs. without it, and the ratio (lift).
WITH role_pay AS (
    SELECT JobRole, AVG(MonthlyIncome) AS role_median_income
    FROM (
        SELECT JobRole, MonthlyIncome,
               ROW_NUMBER() OVER (PARTITION BY JobRole ORDER BY MonthlyIncome) AS rn,
               COUNT(*)     OVER (PARTITION BY JobRole)                        AS n
        FROM employees
    )
    WHERE rn IN ((n + 1) / 2, (n + 2) / 2)
    GROUP BY JobRole
),
flags AS (
    SELECT e.Attrition = 'Yes' AS left_flag,
           'Overtime'                  AS flag, (e.OverTime = 'Yes') AS has_flag FROM employees e
    UNION ALL SELECT e.Attrition = 'Yes', 'Single', (e.MaritalStatus = 'Single') FROM employees e
    UNION ALL SELECT e.Attrition = 'Yes', 'Entry level (JobLevel 1)', (e.JobLevel = 1) FROM employees e
    UNION ALL SELECT e.Attrition = 'Yes', 'Pay below role median', (e.MonthlyIncome < p.role_median_income)
              FROM employees e JOIN role_pay p USING (JobRole)
    UNION ALL SELECT e.Attrition = 'Yes', 'Low job or environment satisfaction',
              (e.JobSatisfaction = 1 OR e.EnvironmentSatisfaction = 1) FROM employees e
    UNION ALL SELECT e.Attrition = 'Yes', 'No stock options', (e.StockOptionLevel = 0) FROM employees e
),
rates AS (
    SELECT flag,
           SUM(has_flag)                                          AS headcount_with_flag,
           ROUND(100.0 * SUM(left_flag * has_flag) / SUM(has_flag), 1)             AS pct_with_flag,
           ROUND(100.0 * SUM(left_flag * (1 - has_flag)) / SUM(1 - has_flag), 1)   AS pct_without_flag
    FROM flags
    GROUP BY flag
)
SELECT *, ROUND(pct_with_flag / pct_without_flag, 2) AS lift
FROM rates
ORDER BY lift DESC;
