-- Monthly trips by zone tier, indexed to the first month = 100 (makes drift visible), D-47.
-- Tiers use the first 3 landed months: busy = top 20% of zones by trips, mid = next 30%, quiet = rest.
WITH first_day AS (SELECT min(pickup_date) AS d FROM nyc_taxi.gold.zone_hour_demand),
base AS (
  SELECT pu_location_id, sum(trip_count) AS trips
  FROM nyc_taxi.gold.zone_hour_demand CROSS JOIN first_day
  WHERE pickup_date < add_months(first_day.d, 3)
  GROUP BY pu_location_id
),
tiers AS (
  SELECT pu_location_id,
         CASE WHEN percent_rank() OVER (ORDER BY trips DESC) < 0.2 THEN 'busy'
              WHEN percent_rank() OVER (ORDER BY trips DESC) < 0.5 THEN 'mid'
              ELSE 'quiet' END AS tier
  FROM base
),
monthly AS (
  SELECT date_format(g.pickup_date, 'yyyy-MM') AS month, t.tier, sum(g.trip_count) AS trips
  FROM nyc_taxi.gold.zone_hour_demand g JOIN tiers t USING (pu_location_id)
  GROUP BY 1, 2
)
SELECT month, to_date(concat(month, '-01')) AS month_start, tier, trips,
       round(100 * trips / first_value(trips) OVER (PARTITION BY tier ORDER BY month), 1) AS index_first_month_100
FROM monthly
