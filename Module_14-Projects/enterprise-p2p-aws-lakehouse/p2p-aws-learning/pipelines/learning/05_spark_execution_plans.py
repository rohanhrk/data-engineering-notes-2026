from pathlib import Path
from decimal import Decimal

from pyspark.sql import SparkSession
from pyspark.sql import functions as F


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
    .appName("P2P Spark Execution Plans")
    .master("local[2]")
    .config("spark.sql.ansi.enabled", "true")
    .config("spark.sql.adaptive.enabled", "true")
    .config("spark.sql.shuffle.partitions", "4")
    .getOrCreate()
)

spark.sparkContext.setLogLevel("WARN")


try:

    po_df = spark.read.parquet(
        PARQUET_PATH.as_posix()
    )

    print("STEP 1: DataFrame created")

    approved_df = po_df.filter(
        (F.col("status") == "APPROVED")
        & (F.col("total_amount") > 50000)
    )

    print("STEP 2: Filter defined")

    selected_df = approved_df.select(
        "po_id",
        "supplier_id",
        "total_amount"
    )

    print("STEP 3: Columns selected")

    print("STEP 4: Executing action")

    selected_df.show(5)

    # Add subsequent experiments here.

    print("\nEXTENDED EXECUTION PLAN")

    selected_df.explain(mode="extended")


    print("\nFORMATTED EXECUTION PLAN")

    selected_df.explain(mode="formatted")


    spark.conf.set(
        "spark.sql.parquet.filterPushdown",
        "true"
    )

    pushdown_df = (
        po_df
        .filter(F.col("total_amount") > 50000)
        .select("po_id", "total_amount")
    )

    pushdown_df.explain("formatted")

    enabled_count = pushdown_df.count()

    spark.conf.set(
        "spark.sql.parquet.filterPushdown",
        "false"
    )

    no_pushdown_df = (
        po_df
        .filter(F.col("total_amount") > 50000)
        .select("po_id", "total_amount")
    )

    no_pushdown_df.explain("formatted")

    disabled_count = no_pushdown_df.count()

    assert enabled_count == disabled_count

    print("PASS: Filter results remain consistent")

    pruned_df = (
        po_df
        .filter(F.col("status") == "APPROVED")
        .select("po_id", "total_amount")
    )

    pruned_df.explain("formatted")

    pruned_df.show(5)

    print(
        "Input partitions:",
        po_df.rdd.getNumPartitions()
    )

    partitioned_df = po_df.repartition(4)

    print(
        "Partitions after repartition:",
        partitioned_df.rdd.getNumPartitions()
    )

    supplier_summary_df = (
        partitioned_df
        .groupBy("supplier_id")
        .agg(
            F.count("*").alias("order_count"),
            F.sum("total_amount").alias("ordered_amount")
        )
    )

    supplier_summary_df.explain("formatted")

    supplier_summary_df.show(truncate=False)

    assert supplier_summary_df.count() == 3

    summary = supplier_summary_df.agg(
        F.sum("order_count").alias("orders"),
        F.sum("ordered_amount").alias("amount")
    ).first()

    assert summary["orders"] == 20214

    assert summary["amount"] == Decimal(
        "1886117000.00"
    )

    print("PASS: Supplier aggregation reconciled")

    adaptive_df = (
        po_df
        .groupBy("supplier_id")
        .agg(
            F.sum("total_amount").alias("ordered_amount")
        )
    )

    print("PLAN BEFORE ACTION")

    adaptive_df.explain("formatted")


    # Safe here: result contains only three supplier rows.

    supplier_rows = adaptive_df.collect()

    print(supplier_rows)


    print("PLAN AFTER ACTION")

    adaptive_df.explain("formatted")

    print(
        "Spark UI URL:",
        spark.sparkContext.uiWebUrl
    )

    input(
        "Inspect Spark UI in your browser. "
        "Press Enter to stop Spark..."
    )

finally:

    spark.stop()