from pathlib import Path

from pyspark.sql import SparkSession
from pyspark.sql import functions as F
from pyspark.sql.types import IntegerType, DecimalType

from decimal import Decimal


PROJECT_ROOT = Path(__file__).resolve().parents[2]

PARQUET_PATH = (
    PROJECT_ROOT
    / "data"
    / "format_comparison"
    / "purchase_orders.parquet"
)

if not PARQUET_PATH.is_file():
    raise FileNotFoundError(PARQUET_PATH)


spark = (
    SparkSession.builder
    .appName("P2P Transformations and Actions")
    .master("local[2]")
    .config("spark.sql.ansi.enabled", "true")
    .getOrCreate()
)

spark.sparkContext.setLogLevel("WARN")


try:

    po_raw_df = spark.read.parquet(
        PARQUET_PATH.as_posix()
    )

    po_df = po_raw_df.select(
        F.col("po_id").cast(IntegerType()),
        F.col("supplier_id").cast(IntegerType()),
        F.col("department_id").cast(IntegerType()),
        "order_date",
        "total_amount",
        "status"
    )

    po_df.printSchema()

    print("Total records:", po_df.count())

    # Add transformation exercises here.

    selected_df = po_df.select(
        "po_id",
        "supplier_id",
        "total_amount"
    )

    selected_df.show(5)

    aliased_df = po_df.select(
        F.col("po_id").alias("purchase_order_id"),
        F.col("total_amount").alias("ordered_amount")
    )

    aliased_df.show(5)

    approved_high_value_df = po_df.filter(
        (F.col("status") == "APPROVED")
        & (F.col("total_amount") > 50000)
    )

    approved_high_value_df.show(10)

    print(
        "Approved high-value orders:",
        approved_high_value_df.count()
    )

    tax_df = po_df.withColumn(
        "estimated_tax",
        (
            F.col("total_amount")
            * F.lit(Decimal("0.18"))
        ).cast(DecimalType(12, 2))
    )

    tax_df.select(
        "po_id",
        "total_amount",
        "estimated_tax"
    ).show(5)

    tax_df = tax_df.withColumn(
        "estimated_total_with_tax",
        (
            F.col("total_amount")
            + F.col("estimated_tax")
        ).cast(DecimalType(14, 2))
    )

    tax_df.select(
        "po_id",
        "total_amount",
        "estimated_tax",
        "estimated_total_with_tax"
    ).show(5)


    classified_df = po_df.withColumn(
        "amount_category",

        F.when(
            F.col("total_amount") >= 100000,
            "HIGH"
        )
        .when(
            F.col("total_amount") >= 50000,
            "MEDIUM"
        )
        .otherwise("LOW")
    )

    classified_df.select(
        "po_id",
        "total_amount",
        "amount_category"
    ).show(10)


    report_df = (
        po_df
        .drop("department_id")
        .withColumnRenamed(
            "total_amount",
            "ordered_amount"
        )
    )

    report_df.show(5)

    print(report_df.columns)

    unique_suppliers_df = (
        po_df
        .select("supplier_id")
        .distinct()
    )

    unique_suppliers_df.show()

    print(
        "Unique suppliers:",
        unique_suppliers_df.count()
    )

    deduplicated_df = po_df.dropDuplicates(
        ["po_id"]
    )

    print(
        "Records after key deduplication:",
        deduplicated_df.count()
    )

    top_orders_df = (
        po_df
        .select(
            "po_id",
            "supplier_id",
            "total_amount"
        )
        .orderBy(
            F.col("total_amount").desc(),
            F.col("po_id").asc()
        )
        .limit(5)
    )

    top_orders_df.show()

    print("Total records:", po_df.count())

    print("First record:", po_df.first())

    print("Three records:", po_df.take(3))

    po_df.show(5)

    # Validate original DataFrame

    assert po_df.count() == 20214

    assert len(po_df.columns) == 6


    # Validate original financial total

    original_total = po_df.agg(
        F.sum("total_amount").alias("total")
    ).first()["total"]

    assert original_total == Decimal(
        "1886117000.00"
    )


    # Validate transformations

    assert tax_df.count() == 20214

    assert classified_df.count() == 20214

    assert "estimated_tax" not in po_df.columns

    assert "amount_category" not in po_df.columns

    assert top_orders_df.count() == 5


    print("PASS: Transformation validation")
finally:

    spark.stop()