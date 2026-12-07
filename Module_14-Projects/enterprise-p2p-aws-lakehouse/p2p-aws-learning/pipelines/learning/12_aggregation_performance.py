from pathlib import Path
from decimal import Decimal
from time import perf_counter
from statistics import median

from pyspark.sql import SparkSession
from pyspark.sql import functions as F
from pyspark import StorageLevel


PROJECT_ROOT = Path(__file__).resolve().parents[2]

PARQUET_PATH = (
    PROJECT_ROOT
    / "data"
    / "format_comparison"
    / "purchase_orders.parquet"
)

EXPECTED_RECORD_COUNT = 20214
EXPECTED_TOTAL_AMOUNT = Decimal("1886117000.00")


spark = (
    SparkSession.builder
    .appName("P2P Aggregation Performance")
    .master("local[2]")
    .config("spark.sql.ansi.enabled", "true")
    .config("spark.sql.shuffle.partitions", "4")
    .config("spark.sql.adaptive.enabled", "False")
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


def benchmark_query(query_builder, runs=3):

    durations = []
    result_rows = None

    for _ in range(runs):

        start_time = perf_counter()

        result_df = query_builder()

        result_rows = result_df.collect()

        end_time = perf_counter()

        durations.append(
            end_time - start_time
        )

    return median(durations), result_rows


def execute_kpi_workload(df):

    results = {}

    for column in [
        "supplier_id",
        "department_id"
    ]:

        results[column] = (
            build_procurement_kpis(
                df,
                [column]
            ).collect()
        )

    return results

try:

    po_df = spark.read.parquet(
        PARQUET_PATH.as_posix()
    )

    print("Source records:", po_df.count())

    # Add experiments here.
    # supplier_kpi_df = build_procurement_kpis(
    #     po_df,
    #     ["supplier_id"]
    # )

    # supplier_kpi_df.explain("formatted")

    # supplier_kpi_df.show(truncate=False, vertical=True)



    # spark.conf.set(
    #     "spark.sql.adaptive.enabled",
    #     "false"
    # )

    # partition_results = []

    # for partition_count in [2, 4, 8, 200]:

    #     spark.conf.set(
    #         "spark.sql.shuffle.partitions",
    #         str(partition_count)
    #     )

    #     elapsed, rows = benchmark_query(
    #         lambda: build_procurement_kpis(
    #             po_df,
    #             ["supplier_id"]
    #         )
    #     )

    #     partition_results.append(
    #         (partition_count, elapsed)
    #     )

    #     assert sum(
    #         row["order_count"] for row in rows
    #     ) == EXPECTED_RECORD_COUNT

    #     assert sum(
    #         row["ordered_amount"] for row in rows
    #     ) == EXPECTED_TOTAL_AMOUNT

    #     print(
    #         f"Partitions: {partition_count}, "
    #         f"Median duration: {elapsed:.4f}s"
    #     )


    # direct_time, direct_rows = benchmark_query(
    #     lambda: build_procurement_kpis(
    #         po_df,
    #         ["supplier_id"]
    #     )
    # )

    # repartition_time, repartition_rows = benchmark_query(
    #     lambda: build_procurement_kpis(
    #         po_df.repartition(8),
    #         ["supplier_id"]
    #     )
    # )

    # print("Direct aggregation:", direct_time)

    # print("With repartition:", repartition_time)

    # assert sorted(
    #     direct_rows,
    #     key=lambda row: row["supplier_id"]
    # ) == sorted(
    #     repartition_rows,
    #     key=lambda row: row["supplier_id"]
    # )

    # print("PASS: Supplier KPI results are identical")

    start = perf_counter()

    uncached_results = execute_kpi_workload(
        po_df
    )

    uncached_time = perf_counter() - start

    print("Uncached workload:", uncached_time)

    start = perf_counter()

    cached_df = po_df.persist(
        StorageLevel.MEMORY_AND_DISK_DESER
    )

    cached_df.count()

    cache_build_time = perf_counter() - start

    print("Cache build time:", cache_build_time)

    print("Storage level:", cached_df.storageLevel)


    start = perf_counter()

    cached_results = execute_kpi_workload(
        cached_df
    )

    cached_time = perf_counter() - start

    print("Cached workload:", cached_time)

    print(
        "Cache-inclusive duration:",
        cache_build_time + cached_time
    )

    build_procurement_kpis(
        cached_df,
        ["supplier_id"]
    ).explain("formatted")


    for column in uncached_results:

        expected = sorted(
            uncached_results[column],
            key=lambda row: row[column]
        )

        actual = sorted(
            cached_results[column],
            key=lambda row: row[column]
        )

        assert expected == actual

    print("PASS: Cached KPI results match")


    cached_df.unpersist(blocking=True)

    skewed_df = (
        spark.range(0, 100000)
        .withColumn(
            "supplier_id",

            F.when(
                F.col("id") < 90000,
                1
            )
            .otherwise(
                F.when(
                    F.col("id") < 95000,
                    2
                ).otherwise(3)
            )
        )
        .withColumn(
            "total_amount",
            F.lit(
                Decimal("100.00")
            ).cast("decimal(12,2)")
        )
    )

    skewed_df.groupBy("supplier_id").count().show()

    skewed_partition_df = skewed_df.repartition(
        4,
        "supplier_id"
    )

    (
        skewed_partition_df
        .withColumn(
            "partition_id",
            F.spark_partition_id()
        )
        .groupBy("partition_id")
        .count()
        .orderBy("partition_id")
        .show()
    )

    spark.conf.set(
        "spark.sql.shuffle.partitions",
        "200"
    )

    for aqe_enabled in ["false", "true"]:

        spark.conf.set(
            "spark.sql.adaptive.enabled",
            aqe_enabled
        )

        print("\nAQE enabled:", aqe_enabled)

        result_df = build_procurement_kpis(
            po_df,
            ["supplier_id"]
        )

        print("PLAN BEFORE EXECUTION")

        result_df.explain("formatted")

        rows = result_df.collect()

        print("PLAN AFTER EXECUTION")

        result_df.explain("formatted")

        assert sum(
            row["order_count"] for row in rows
        ) == EXPECTED_RECORD_COUNT

        assert sum(
            row["ordered_amount"] for row in rows
        ) == EXPECTED_TOTAL_AMOUNT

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
