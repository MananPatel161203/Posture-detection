-- Read-only example queries for posture_history_v1.sqlite3.
-- Times are milliseconds. Dates use each session's local start date.
SELECT start_local_date, elapsed_ms, upright_ms, slouch_ms, unknown_ms,
       excluded_ms, score_pct, coverage_pct, slouch_episodes, alert_count
FROM session_summary
WHERE status = 'complete'
ORDER BY started_at_utc DESC;

-- Daily scores are weighted by classified duration, not simple session averages.
SELECT local_date, session_count, ROUND(score_pct, 2) AS score_pct,
       ROUND(coverage_pct, 2) AS coverage_pct, classified_ms / 1000.0 AS classified_seconds
FROM daily_summary
ORDER BY local_date DESC;

-- Detector provenance: classified time by rule, ML or fallback.
SELECT source, SUM(end_ms-start_ms) / 1000.0 AS classified_seconds
FROM posture_intervals
JOIN sessions USING (session_id)
WHERE posture IN ('upright','slouch') AND status = 'complete'
GROUP BY source
ORDER BY classified_seconds DESC;

-- Quality check: # of sessions with incomplete accounting (expected zero).
SELECT session_id, elapsed_ms, upright_ms + slouch_ms + unknown_ms + excluded_ms AS accounted_ms
FROM session_summary
WHERE elapsed_ms != upright_ms + slouch_ms + unknown_ms + excluded_ms;
