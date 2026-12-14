-- 02_segment_rates.sql
-- Attrition rate by segment. Output is "long" (dimension, segment, ...) so one
-- CSV holds every cut and the charts can filter it.

-- name: overall_rate
SELECT COUNT(*)                               AS headcount,
       SUM(Attrition = 'Yes')                 AS leavers,
       ROUND(AVG(Attrition = 'Yes') * 100, 1) AS attrition_pct
FROM employees;

-- name: segment_rates
WITH labelled AS (
    -- Turn coded / continuous fields into readable bands once, here.
    SELECT
        Attrition = 'Yes'                                        AS left_flag,
        Department,
        JobRole,
        OverTime,
        MaritalStatus,
        REPLACE(BusinessTravel, '_', ' ')                        AS BusinessTravel,
        'Level ' || JobLevel                                     AS JobLevel,
        CASE WHEN Age < 25 THEN '18-24' WHEN Age < 35 THEN '25-34'
             WHEN Age < 45 THEN '35-44' ELSE '45+' END           AS AgeBand,
        CASE WHEN YearsAtCompany < 2 THEN '0-1 yrs'
             WHEN YearsAtCompany < 5 THEN '2-4 yrs'
             WHEN YearsAtCompany < 10 THEN '5-9 yrs'
             ELSE '10+ yrs' END                                  AS TenureBand,
        -- 1 = Low ... 4 = Very High in the IBM codebook
        CASE JobSatisfaction WHEN 1 THEN '1 Low' WHEN 2 THEN '2 Medium'
             WHEN 3 THEN '3 High' ELSE '4 Very high' END         AS JobSatisfaction,
        CASE WorkLifeBalance WHEN 1 THEN '1 Bad' WHEN 2 THEN '2 Good'
             WHEN 3 THEN '3 Better' ELSE '4 Best' END            AS WorkLifeBalance,
        'Level ' || StockOptionLevel                             AS StockOptionLevel
    FROM employees
),
unpivoted AS (
    SELECT 'Department' AS dimension, Department AS segment, left_flag FROM labelled
    UNION ALL SELECT 'Job role', JobRole, left_flag FROM labelled
    UNION ALL SELECT 'Overtime', OverTime, left_flag FROM labelled
    UNION ALL SELECT 'Marital status', MaritalStatus, left_flag FROM labelled
    UNION ALL SELECT 'Business travel', BusinessTravel, left_flag FROM labelled
    UNION ALL SELECT 'Job level', JobLevel, left_flag FROM labelled
    UNION ALL SELECT 'Age band', AgeBand, left_flag FROM labelled
    UNION ALL SELECT 'Tenure', TenureBand, left_flag FROM labelled
    UNION ALL SELECT 'Job satisfaction', JobSatisfaction, left_flag FROM labelled
    UNION ALL SELECT 'Work-life balance', WorkLifeBalance, left_flag FROM labelled
    UNION ALL SELECT 'Stock option level', StockOptionLevel, left_flag FROM labelled
)
SELECT dimension,
       segment,
       COUNT(*)                               AS headcount,
       SUM(left_flag)                         AS leavers,
       ROUND(AVG(left_flag) * 100, 1)         AS attrition_pct
FROM unpivoted
GROUP BY dimension, segment
ORDER BY dimension, attrition_pct DESC;
