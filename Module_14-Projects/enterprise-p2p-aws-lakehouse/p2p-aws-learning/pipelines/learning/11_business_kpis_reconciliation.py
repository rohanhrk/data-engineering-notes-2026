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

EXPECTED_RECORD_COUNT = 20214

EXPECTED_TOTAL_AMOUNT = Decimal(
    "1886117000.00"
)

if not PARQUET_PATH.is_file():
    raise FileNotFoundError(PARQUET_PATH)


spark = (
    SparkSession.builder
    .appName("P2P Business KPIs")
    .master("local[2]")
    .config("spark.sql.ansi.enabled", "true")
    .getOrCreate()
)

spark.sparkContext.setLogLevel("WARN")

def build_procurement_kpis(df, group_columns):

    return (
        df
        .groupBy(*group_columns)
        .agg(

            F.count("*").alias("order_count"),

            F.sum("total_amount").alias("ordered_amount"),

            F.round(
                F.avg("total_amount"),
                2
            ).alias("average_amount"),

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

            F.count(
                F.when(
                    F.col("total_amount") >= 100000,
                    1
                )
            ).alias("high_value_orders")
        )
        .withColumn(
            "approval_percentage",

            F.round(
                F.col("approved_orders")
                / F.col("order_count")
                * 100,
                2
            )
        )
    )

def reconcile_kpis(
    df,
    dataset_name,
    expected_count,
    expected_amount
):

    result = df.agg(

        F.sum("order_count")
        .alias("actual_count"),

        F.sum("ordered_amount")
        .alias("actual_amount")

    ).first()

    actual_count = result["actual_count"]

    actual_amount = result["actual_amount"]

    if actual_count is None:
        actual_count = 0

    if actual_amount is None:
        actual_amount = Decimal("0.00")

    count_difference = (
        actual_count - expected_count
    )

    amount_difference = (
        actual_amount - expected_amount
    )

    is_matched = (
        count_difference == 0
        and amount_difference == 0
    )

    return {
        "dataset": dataset_name,
        "expected_count": expected_count,
        "actual_count": actual_count,
        "count_difference": count_difference,
        "expected_amount": expected_amount,
        "actual_amount": actual_amount,
        "amount_difference": amount_difference,
        "status": (
            "MATCHED"
            if is_matched
            else "MISMATCH"
        )
    }
try:

    po_df = spark.read.parquet(
        PARQUET_PATH.as_posix()
    )

    po_df = po_df.select(
        F.col("po_id").cast("int"),
        F.col("supplier_id").cast("int"),
        F.col("department_id").cast("int"),
        "order_date",
        "total_amount",
        "status"
    )

    # Add subsequent implementations here.

    overall_kpi_df = po_df.agg(

        F.count("*").alias("total_orders"),

        F.countDistinct("supplier_id").alias("total_suppliers"),

        F.sum("total_amount").alias("total_ordered_amount"),

        F.round(
            F.avg("total_amount"),
            2
        ).alias("average_order_amount"),

        F.max("total_amount")
        .alias("maximum_order_amount"),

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

    overall_kpi_df = overall_kpi_df.withColumn(
        "approval_percentage",

        F.round(
            F.when(
                F.col("total_orders") > 0,

                F.col("approved_orders")
                / F.col("total_orders")
                * 100
            ),
            2
        )
    )

    overall_kpi_df.show(
        truncate=False,
        vertical=True
    )

    supplier_kpi_df = build_procurement_kpis(
        po_df,
        ["supplier_id"]
    )

    supplier_kpi_df.orderBy(
        F.col("ordered_amount").desc()
    ).show(truncate=False)


    department_kpi_df = build_procurement_kpis(
        po_df,
        ["department_id"]
    )

    department_kpi_df.orderBy(
        F.col("ordered_amount").desc()
    ).show(truncate=False)

    supplier_department_kpi_df = (
        build_procurement_kpis(
            po_df,
            [
                "supplier_id",
                "department_id"
            ]
        )
    )

    supplier_department_kpi_df.show(
        truncate=False
    )

    monthly_source_df = po_df.withColumn(
        "order_month",

        F.trunc(
            F.col("order_date"),
            "month"
        )
    )

    monthly_kpi_df = build_procurement_kpis(
        monthly_source_df,
        ["order_month"]
    )

    monthly_kpi_df.orderBy(
        "order_month"
    ).show(truncate=False)

    overall_result = overall_kpi_df.first()

    total_ordered_amount = overall_result[
        "total_ordered_amount"
    ]

    supplier_share_df = supplier_kpi_df.withColumn(
        "ordered_amount_share_pct",

        F.round(
            F.when(
                F.lit(total_ordered_amount) > 0,

                F.col("ordered_amount")
                / F.lit(total_ordered_amount)
                * 100
            ),
            2
        )
    )

    supplier_share_df.select(
        "supplier_id",
        "ordered_amount",
        "ordered_amount_share_pct"
    ).orderBy(
        F.col("ordered_amount_share_pct").desc()
    ).show(truncate=False)


    kpi_datasets = {

        "SUPPLIER_KPIS": supplier_kpi_df,

        "DEPARTMENT_KPIS": department_kpi_df,

        "MONTHLY_KPIS": monthly_kpi_df,

        "SUPPLIER_DEPARTMENT_KPIS": supplier_department_kpi_df
    }


    reconciliation_results = []


    for dataset_name, df in kpi_datasets.items():

        result = reconcile_kpis(
            df,
            dataset_name,
            EXPECTED_RECORD_COUNT,
            EXPECTED_TOTAL_AMOUNT
        )

        reconciliation_results.append(result)

        print(result)

    reconciliation_df = spark.createDataFrame(
        reconciliation_results
    )

    reconciliation_df.select(
        "dataset",
        "expected_count",
        "actual_count",
        "count_difference",
        "expected_amount",
        "actual_amount",
        "amount_difference",
        "status"
    ).show(truncate=False)

    failed_datasets = [
        result["dataset"]

        for result in reconciliation_results

        if result["status"] != "MATCHED"
    ]


    if failed_datasets:

        raise ValueError(
            f"Reconciliation failed: {failed_datasets}"
        )


    print(
        "PASS: All KPI datasets reconciled"
    )


finally:

    spark.stop()