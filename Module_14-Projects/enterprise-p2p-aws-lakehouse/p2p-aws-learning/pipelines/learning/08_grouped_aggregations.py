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

spark = (
    SparkSession.builder
    .appName("P2P Grouped Aggregations")
    .master("local[2]")
    .config("spark.sql.ansi.enabled", "true")
    .getOrCreate()
)

spark.sparkContext.setLogLevel("WARN")

try:

    po_df = spark.read.parquet(
        PARQUET_PATH.as_posix()
    )

    # Add the following implementations here.
    supplier_count_df = (
        po_df
        .groupBy("supplier_id")
        .agg(
            F.count("*").alias("order_count")
        )
    )

    supplier_count_df.show()

    supplier_summary_df = (
        po_df
        .groupBy("supplier_id")
        .agg(
            F.count("*").alias("order_count"),
            F.sum("total_amount").alias("ordered_amount"),
            F.avg("total_amount").alias("average_amount"),
            F.min("total_amount").alias("minimum_amount"),
            F.max("total_amount").alias("maximum_amount")
        )
        .orderBy(
            F.col("ordered_amount").desc()
        )
    )

    supplier_summary_df.show(truncate=False)

    supplier_summary_df.printSchema()

    department_summary_df = (
        po_df
        .groupBy("department_id")
        .agg(
            F.count("*").alias("order_count"),
            F.sum("total_amount").alias("department_spend")
        )
        .orderBy(
            F.col("department_spend").desc()
        )
    )

    department_summary_df.show()

    approved_supplier_df = (
        po_df
        .filter(F.col("status") == "APPROVED")
        .groupBy("supplier_id")
        .agg(
            F.sum("total_amount").alias("approved_amount")
        )
    )

    approved_supplier_df.show()

    high_spend_suppliers_df = (
        po_df
        .groupBy("supplier_id")
        .agg(
            F.sum("total_amount").alias("ordered_amount")
        )
        .filter(
            F.col("ordered_amount") > 500000000
        )
    )

    high_spend_suppliers_df.show()

    supplier_department_df = (
        po_df
        .groupBy(
            "supplier_id",
            "department_id"
        )
        .agg(
            F.count("*").alias("order_count"),
            F.sum("total_amount").alias("ordered_amount")
        )
        .orderBy("supplier_id", "department_id")
    )

    supplier_department_df.show(truncate=False)

    supplier_status_df = (
        po_df
        .groupBy("supplier_id")
        .agg(
            F.count("*").alias("total_orders"),

            F.count(
                F.when(
                    F.col("status") == "APPROVED",
                    1
                )
            ).alias("approved_orders"),

            F.count(
                F.when(
                    F.col("status") == "DRAFT",
                    1
                )
            ).alias("draft_orders")
        )
    )

    supplier_status_df.show()

    supplier_amount_df = (
        po_df
        .groupBy("supplier_id")
        .agg(
            F.sum("total_amount")
            .alias("total_ordered_amount"),

            F.sum(
                F.when(
                    F.col("status") == "APPROVED",
                    F.col("total_amount")
                ).otherwise(0)
            ).alias("approved_amount"),

            F.sum(
                F.when(
                    F.col("status") == "DRAFT",
                    F.col("total_amount")
                ).otherwise(0)
            ).alias("draft_amount")
        )
    )

    supplier_amount_df.show(truncate=False)

    approved_average_df = (
        po_df
        .groupBy("supplier_id")
        .agg(
            F.avg(
                F.when(
                    F.col("status") == "APPROVED",
                    F.col("total_amount")
                )
            ).alias("average_approved_amount")
        )
    )

    approved_average_df.show()

    supplier_kpi_df = (
        po_df
        .groupBy("supplier_id")
        .agg(
            F.count("*").alias("total_orders"),

            F.sum("total_amount").alias("total_ordered_amount"),

            F.count(
                F.when(
                    F.col("status") == "APPROVED",
                    1
                )
            ).alias("approved_orders"),

            F.count(
                F.when(
                    F.col("status") == "DRAFT",
                    1
                )
            ).alias("draft_orders"),

            F.sum(
                F.when(
                    F.col("status") == "APPROVED",
                    F.col("total_amount")
                ).otherwise(0)
            ).alias("approved_amount"),

            F.sum(
                F.when(
                    F.col("status") == "DRAFT",
                    F.col("total_amount")
                ).otherwise(0)
            ).alias("draft_amount"),

            F.count(
                F.when(
                    F.col("total_amount") >= 100000,
                    1
                )
            ).alias("high_value_orders")
        )
    )

    supplier_kpi_df.show(truncate=False)

    supplier_kpi_df = supplier_kpi_df.withColumn(
        "approval_percentage",

        F.round(
            (
                F.col("approved_orders")
                / F.col("total_orders")
            ) * 100,
            2
        )
    )

    supplier_kpi_df.show(truncate=False)

    from decimal import Decimal

    reconciliation = supplier_kpi_df.agg(
        F.sum("total_orders").alias("orders"),

        F.sum("total_ordered_amount").alias("amount"),

        F.sum("approved_orders").alias("approved"),

        F.sum("draft_orders").alias("draft"),

        F.sum("approved_amount").alias("approved_amount"),

        F.sum("draft_amount").alias("draft_amount")

    ).first()

    assert reconciliation["orders"] == 20214

    assert reconciliation["amount"] == Decimal(
        "1886117000.00"
    )

    print("PASS: Record count reconciled")
    print("PASS: Financial amount reconciled")

    print(reconciliation)

    other_order_count = (
        reconciliation["orders"]
        - reconciliation["approved"]
        - reconciliation["draft"]
    )

    other_order_amount = (
        reconciliation["amount"]
        - reconciliation["approved_amount"]
        - reconciliation["draft_amount"]
    )

    print("Other status orders:", other_order_count)

    print("Other status amount:", other_order_amount)

finally:
    spark.stop()