-- Per replayed month: WAPE (all zones) of each contender and the champion version recorded by that run, D-47.
WITH latest AS (
  SELECT * FROM nyc_taxi.ml.model_evaluation
  WHERE split LIKE 'eval_%' AND bucket = 'all'
  QUALIFY row_number() OVER (PARTITION BY split, model ORDER BY run_utc DESC) = 1
)
SELECT
  replace(split, 'eval_', '') AS month,
  max(model_version) AS champion_version_at_run,
  round(max(CASE WHEN model = 'lightgbm' THEN wape END), 4) AS lightgbm_wape,
  round(max(CASE WHEN model = 'historical_mean' THEN wape END), 4) AS historical_mean_wape,
  round(max(CASE WHEN model = 'champion_deployed' THEN wape END), 4) AS deployed_champion_wape,
  round(max(CASE WHEN model = 'seasonal_naive' THEN wape END), 4) AS seasonal_naive_wape
FROM latest
GROUP BY split
ORDER BY month
