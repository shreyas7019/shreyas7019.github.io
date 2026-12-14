-- 03_window_functions.sql
-- Window functions: ranking, shares of a total, running totals and
-- within-group quartiles.

-- name: role_ranking
-- Rank job roles by attrition rate, show each role's share of all leavers
-- (SUM() OVER () = company-wide total) and its gap to the company rate.
WITH roles AS (
    SELECT JobRole,
           COUNT(*)               AS headcount,
           SUM(Attrition = 'Yes') AS leavers
    FROM employees
    GROUP BY JobRole
)
SELECT JobRole,
       headcount,
       leavers,
       ROUND(100.0 * leavers / headcount, 1)                         AS attrition_pct,
       RANK() OVER (ORDER BY 1.0 * leavers / headcount DESC)         AS rate_rank,
       ROUND(100.0 * leavers / SUM(leavers) OVER (), 1)              AS share_of_all_leavers_pct,
       ROUND(100.0 * leavers / headcount
             - 100.0 * SUM(leavers) OVER () / SUM(headcount) OVER (), 1) AS pts_vs_company
FROM roles
ORDER BY rate_rank;

-- name: pay_quartile_within_level
-- Pay is compared with peers at the SAME job level (NTILE partitioned by
-- JobLevel), so "Q1" means "lowest-paid quarter of your level", not just junior.
WITH ranked AS (
    SELECT Attrition,
           JobLevel,
           NTILE(4) OVER (PARTITION BY JobLevel ORDER BY MonthlyIncome) AS pay_quartile
    FROM employees
)
SELECT 'Q' || pay_quartile                   AS pay_quartile_within_level,
       COUNT(*)                              AS headcount,
       SUM(Attrition = 'Yes')                AS leavers,
       ROUND(AVG(Attrition = 'Yes') * 100, 1) AS attrition_pct
FROM ranked
GROUP BY pay_quartile
ORDER BY pay_quartile;

-- name: tenure_cumulative
-- Leavers by completed years at the company, with a running share of all
-- leavers (SUM() OVER (ORDER BY ...)) to show how early people leave.
-- Note: this is a cross-section (tenure at the time of the snapshot), not a
-- tracked cohort.
WITH by_year AS (
    SELECT YearsAtCompany,
           COUNT(*)               AS headcount,
           SUM(Attrition = 'Yes') AS leavers
    FROM employees
    GROUP BY YearsAtCompany
)
SELECT YearsAtCompany,
       headcount,
       leavers,
       ROUND(100.0 * leavers / headcount, 1)                       AS attrition_pct,
       SUM(leavers) OVER (ORDER BY YearsAtCompany)                 AS cumulative_leavers,
       ROUND(100.0 * SUM(leavers) OVER (ORDER BY YearsAtCompany)
             / SUM(leavers) OVER (), 1)                            AS cumulative_share_pct
FROM by_year
ORDER BY YearsAtCompany;
