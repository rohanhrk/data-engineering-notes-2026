from pyspark.sql import SparkSession
from pyspark.sql import functions as F

spark = (
    SparkSession.builder
    .appName("P2P Negative Tests")
    .master("local[2]")
    .config("spark.sql.ansi.enabled", "true")
    .getOrCreate()
)

try:

    test_df = spark.createDataFrame(
        [
            ("101", "75000.00"),
            ("102", "INVALID")
        ],
        ["po_id", "total_amount"]
    )

    test_df = test_df.withColumn(
        "total_amount",
        F.expr("try_cast(total_amount as decimal(12,2))")
    )

    test_df.show()

    invalid_count = test_df.filter(
        F.col("total_amount").isNull()
    ).count()

    assert invalid_count == 1

    print("PASS: Invalid amount detected")

    overflow_df = spark.createDataFrame(
        [
            ("9999999999.99",),
            ("10000000000.00",)
        ],
        ["amount"]
    )

    overflow_df.select(
        "amount",
        F.expr(
            "try_cast(amount as decimal(12,2))"
        ).alias("converted_amount")
    ).show()

    invalid_df = spark.createDataFrame(
        [
            ("101", "75000.00"),
            ("102", "0.00"),
            ("103", "-5000.00")
        ],
        ["po_id", "total_amount"]
    )

    invalid_count = (
        invalid_df.select(
            "po_id",
            F.expr(
                "try_cast(total_amount as decimal(12, 2))"
            ).alias("total_amount")
        ).filter(
            F.col("total_amount") <= 0.0
        )
    ).count()

    print(f"invalid amount counts: {invalid_count}")

finally:
    spark.stop()