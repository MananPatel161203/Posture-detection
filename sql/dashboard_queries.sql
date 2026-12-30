-- Bind :start_date and :end_date in YYYY-MM-DD format.
-- These read-only examples use the existing daily_summary view.
-- Weighted period KPIs, correctly handling unavailable scores and coverage:
SELECT COALESCE(SUM(session_count),0) AS sessions,
       COALESCE(SUM(elapsed_ms),0) AS camera_ms,
       100.0*SUM(upright_ms)/NULLIF(SUM(classified_ms),0) AS score_pct,
       100.0*SUM(classified_ms)/NULLIF(SUM(elapsed_ms)-SUM(excluded_ms),0) AS coverage_pct
FROM daily_summary
WHERE local_date BETWEEN :start_date AND :end_date;

-- Calendar-month rollup, using only dates inside the selected range:
SELECT substr(local_date,1,7) AS month,
       SUM(session_count) AS sessions,
       SUM(upright_ms) AS upright_ms,
       SUM(slouch_ms) AS slouch_ms,
       SUM(unknown_ms) AS unknown_ms,
       SUM(excluded_ms) AS excluded_ms,
       100.0*SUM(upright_ms)/NULLIF(SUM(classified_ms),0) AS score_pct
FROM daily_summary
WHERE local_date BETWEEN :start_date AND :end_date
GROUP BY substr(local_date,1,7)
ORDER BY month;
