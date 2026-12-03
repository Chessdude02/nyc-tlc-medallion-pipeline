-- Share of rows quarantined per source month (data quality over time), D-47.
WITH s AS (SELECT source_month, count(*) AS n FROM nyc_taxi.silver.yellow_trips GROUP BY 1),
q AS (SELECT source_month, count(*) AS n FROM nyc_taxi.silver.yellow_trips_quarantine GROUP BY 1)
SELECT s.source_month AS month, s.n AS silver_rows, coalesce(q.n, 0) AS quarantined_rows,
       round(100 * coalesce(q.n, 0) / (s.n + coalesce(q.n, 0)), 2) AS quarantined_pct
FROM s LEFT JOIN q USING (source_month)
ORDER BY month
