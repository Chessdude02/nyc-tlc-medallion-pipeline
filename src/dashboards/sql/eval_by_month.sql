-- Error on each replayed month for every model (latest run per month), D-47.
SELECT
  replace(split, 'eval_', '') AS month,
  model,
  bucket,
  round(wape, 4) AS wape,
  round(mae, 3) AS mae,
  round(rmse, 3) AS rmse,
  model_version AS champion_version_at_run
FROM nyc_taxi.ml.model_evaluation
WHERE split LIKE 'eval_%'
QUALIFY row_number() OVER (PARTITION BY split, model, bucket ORDER BY run_utc DESC) = 1
