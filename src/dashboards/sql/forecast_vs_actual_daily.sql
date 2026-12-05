-- Forward forecasts vs what actually happened, per day. Only days whose actuals have landed, D-47.
WITH landed AS (SELECT max(pickup_hour) AS last_hour FROM nyc_taxi.gold.zone_hour_demand)
SELECT
  to_date(p.pickup_hour) AS day,
  p.model_version,
  round(sum(p.predicted_trips)) AS predicted_trips,
  sum(coalesce(g.trip_count, 0)) AS actual_trips
FROM nyc_taxi.gold.demand_predictions p
CROSS JOIN landed
LEFT JOIN nyc_taxi.gold.zone_hour_demand g
  ON g.pu_location_id = p.pu_location_id AND g.pickup_hour = p.pickup_hour
WHERE p.pickup_hour <= landed.last_hour
GROUP BY 1, 2
