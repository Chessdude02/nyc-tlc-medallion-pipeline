"""Local Spark + Delta work end to end: write, read, version history."""


def test_delta_write_read_and_history(spark, tmp_path):
    path = str(tmp_path / "smoke")
    spark.range(10).write.format("delta").save(path)
    spark.range(10, 15).write.format("delta").mode("append").save(path)

    assert spark.read.format("delta").load(path).count() == 15
    # Time travel: version 0 has only the first write.
    assert spark.read.format("delta").option("versionAsOf", 0).load(path).count() == 10
    history = spark.sql(f"DESCRIBE HISTORY delta.`{path}`").collect()
    assert len(history) == 2


def test_delta_schema_enforcement_rejects_wrong_type(spark, tmp_path):
    import pytest
    from pyspark.errors import AnalysisException

    path = str(tmp_path / "enforce")
    spark.createDataFrame([(1,)], "id INT").write.format("delta").save(path)
    with pytest.raises(AnalysisException):
        spark.createDataFrame([("x", 1)], "id STRING, extra INT").write.format("delta").mode(
            "append"
        ).save(path)
