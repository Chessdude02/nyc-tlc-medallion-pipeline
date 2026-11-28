-- One-time setup (D-23). Run in the workspace SQL editor before the first `databricks bundle deploy`.
-- No storage location given: on Free Edition the catalog uses default storage (worked in Phase 0).
-- The bundle cannot create it: the catalogs API returns 400 INVALID_STATE "Metastore storage root URL does not exist".
CREATE CATALOG IF NOT EXISTS nyc_taxi
COMMENT 'NYC TLC yellow taxi lakehouse + demand forecasting (portfolio project)';
