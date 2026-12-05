-- One row per forecast week: accuracy once actuals exist, else "waiting for actuals", D-47.
WITH landed AS (SELECT max(pickup_hour) AS last_hour FROM nyc_taxi.gold.zone_hour_demand),
weeks AS (
  SELECT
    p.forecast_origin,
    p.model_version,
    p.model_type,
    max(p.pickup_hour) AS last_forecast_hour,
    sum(p.predicted_trips) AS predicted,
    sum(coalesce(g.trip_count, 0)) AS actual,
    sum(abs(p.predicted_trips - coalesce(g.trip_count, 0))) AS abs_error
  FROM nyc_taxi.gold.demand_predictions p
  LEFT JOIN nyc_taxi.gold.zone_hour_demand g
    ON g.pu_location_id = p.pu_location_id AND g.pickup_hour = p.pickup_hour
  GROUP BY 1, 2, 3
)
SELECT
  date_format(forecast_origin, 'yyyy-MM-dd') AS forecast_week,
  model_version,
  model_type,
  round(predicted) AS predicted_trips,
  CASE WHEN last_forecast_hour <= landed.last_hour THEN actual END AS actual_trips,
  CASE WHEN last_forecast_hour <= landed.last_hour THEN round(abs_error / actual, 4) END AS wape,
  CASE WHEN last_forecast_hour <= landed.last_hour THEN round((predicted - actual) / actual, 4) END AS bias,
  CASE WHEN last_forecast_hour <= landed.last_hour THEN 'scored' ELSE 'waiting for actuals' END AS status
FROM weeks CROSS JOIN landed
ORDER BY forecast_week
