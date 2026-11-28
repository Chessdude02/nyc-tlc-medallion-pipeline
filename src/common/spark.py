"""Spark session factory with open-source Delta Lake enabled."""

from __future__ import annotations

from pyspark.sql import SparkSession

from src.common.config import Config

DELTA_CONF = {
    "spark.sql.extensions": "io.delta.sql.DeltaSparkSessionExtension",
    "spark.sql.catalog.spark_catalog": "org.apache.spark.sql.delta.catalog.DeltaCatalog",
}


def get_spark(app_name: str, cfg: Config | None = None, extra_conf: dict | None = None):
    """Return a SparkSession with Delta enabled.

    Locally, the Delta JARs are fetched by `configure_spark_with_delta_pip` (from
    Maven Central on first use, then cached). On a cloud cluster the JARs are
    expected to be installed already, so the builder is used as-is (unverified until
    Phase 1 picks the platform).
    """
    cfg = cfg or Config.from_env()
    builder = (
        SparkSession.builder.appName(app_name)
        .config("spark.sql.shuffle.partitions", str(cfg.shuffle_partitions))
        .config("spark.sql.session.timeZone", "UTC")
    )
    for key, value in {**DELTA_CONF, **(extra_conf or {})}.items():
        builder = builder.config(key, value)

    if cfg.env == "local":
        from delta import configure_spark_with_delta_pip

        builder = builder.master(cfg.spark_master).config("spark.ui.showConsoleProgress", "false")
        builder = configure_spark_with_delta_pip(builder)

    spark = builder.getOrCreate()
    spark.sparkContext.setLogLevel("WARN")
    return spark
