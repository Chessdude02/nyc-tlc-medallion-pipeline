"""Names and paths for Unity Catalog objects (decision D-18).

One place for every catalog, schema, Volume and folder name. Pipeline code, jobs and
scripts read names from here instead of typing strings. The defaults must match the
variables in `databricks.yml`; `tests/test_config.py` checks that.
"""

from dataclasses import dataclass

DEFAULT_CATALOG = "nyc_taxi"

# Medallion schemas plus the raw (files) and ml (features, predictions, models) schemas.
SCHEMA_RAW = "raw"
SCHEMA_BRONZE = "bronze"
SCHEMA_SILVER = "silver"
SCHEMA_GOLD = "gold"
SCHEMA_ML = "ml"
ALL_SCHEMAS = (SCHEMA_RAW, SCHEMA_BRONZE, SCHEMA_SILVER, SCHEMA_GOLD, SCHEMA_ML)

# One managed Volume in the raw schema holds all files (decision D-17).
RAW_VOLUME = "tlc"

# Folders inside the Volume.
FOLDER_LANDING_YELLOW = "landing/yellow"  # Auto Loader reads only this folder
FOLDER_REPLAY_YELLOW = "replay/yellow"  # held-back months; the replay job moves one at a time
FOLDER_REFERENCE = "reference"  # taxi zone lookup
FOLDER_MANIFEST = "manifest"  # manifest.csv written by scripts/download_tlc.ps1 (sizes + SHA-256)
ZONE_LOOKUP_FILE = "taxi_zone_lookup.csv"
MANIFEST_FILE = "manifest.csv"

# Table written by the landing inventory job (Phase 2, D-25).
TABLE_LANDING_INVENTORY = "landing_inventory"  # in schema raw

# Pipeline tables (Phase 3). Schema in the comment.
TABLE_BRONZE_TRIPS = "yellow_trips_raw"  # bronze (streaming table, Auto Loader)
TABLE_FLAGGED_TRIPS = "yellow_trips_flagged"  # private to the pipeline, not published
TABLE_SILVER_TRIPS = "yellow_trips"  # silver
TABLE_QUARANTINE = "yellow_trips_quarantine"  # silver
TABLE_ZONES = "taxi_zones"  # silver
TABLE_ZONE_HOUR_DEMAND = "zone_hour_demand"  # gold
TABLE_DAILY_BOROUGH = "daily_borough_summary"  # gold
TABLE_PIPELINE_REPORT = "pipeline_run_report"  # raw; appended by the pipeline_report job

# Delta needs this table feature before a table can hold TIMESTAMP_NTZ columns (D-26, D-31).
# Applied to every pipeline table; tests/test_pipeline_definitions.py checks none is missing.
NTZ_TABLE_PROPERTIES = {"delta.feature.timestampNtz": "supported"}

# Pipeline configuration key that carries the catalog name (set in resources/pipeline.yml).
PIPELINE_CONF_CATALOG = "nyc_taxi.catalog"


@dataclass(frozen=True)
class Names:
    """Fully qualified names for one catalog."""

    catalog: str = DEFAULT_CATALOG

    def schema(self, schema: str) -> str:
        if schema not in ALL_SCHEMAS:
            raise ValueError(f"unknown schema {schema!r}; expected one of {ALL_SCHEMAS}")
        return f"{self.catalog}.{schema}"

    def table(self, schema: str, table: str) -> str:
        if not table or "." in table:
            raise ValueError(f"table must be a bare name, got {table!r}")
        return f"{self.schema(schema)}.{table}"

    @property
    def volume_root(self) -> str:
        return f"/Volumes/{self.catalog}/{SCHEMA_RAW}/{RAW_VOLUME}"

    def volume_path(self, folder: str) -> str:
        return f"{self.volume_root}/{folder.strip('/')}"


def month_file_name(year: int, month: int, service: str = "yellow") -> str:
    """TLC file name for one month, e.g. yellow_tripdata_2024-01.parquet."""
    if not 1 <= month <= 12:
        raise ValueError(f"month must be 1..12, got {month}")
    if year < 2009:
        raise ValueError(f"TLC trip records start in 2009, got {year}")
    return f"{service}_tripdata_{year:04d}-{month:02d}.parquet"


# ---------- ML (Phase 4) ----------
LOCAL_TZ = "America/New_York"  # TLC timestamps are wall-clock time in this zone (D-26)
HORIZON_HOURS = 168  # forecast 7 days ahead: every feature is at least 168 h old (D-33)

TABLE_FEATURES = "zone_hour_features"  # schema ml
TABLE_MODEL_EVALUATION = "model_evaluation"  # schema ml, one row per model x split x bucket per run
REGISTERED_MODEL = "zone_demand_lgbm"  # schema ml -> nyc_taxi.ml.zone_demand_lgbm
ALIAS_CHAMPION = "champion"
ALIAS_CHALLENGER = "challenger"
EXPERIMENT_NAME = "nyc_taxi_demand"  # created under /Users/<current user>/

# ---------- Replay + retraining (Phase 5) ----------
TABLE_REPLAY_LOG = "replay_log"  # schema ml: one row per replayed month (D-41)
TABLE_PREDICTIONS = "demand_predictions"  # schema gold: batch forecasts from the champion (D-44)
MIN_WAPE_GAIN = 0.02  # challenger must cut overall WAPE by >= 2% relative (D-43)
MAX_BUSY_REGRESSION = 0.01  # and may not be > 1% relative worse in the busy bucket (D-43)
