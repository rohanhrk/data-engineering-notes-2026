from pathlib import Path
from decimal import Decimal
from time import perf_counter

from pyspark.sql import SparkSession, DataFrame
from pyspark.sql import functions as F
from list import List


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
    .appName("P2P Aggregation Assessment")
    .master("local[2]")
    .config("spark.sql.ansi.enabled", "true")
    .config("spark.sql.shuffle.partitions", "4")
    .config("spark.sql.adaptive.enabled", "true")
    .getOrCreate()
)

spark.sparkContext.setLogLevel("WARN")

def procurement_kpi(df:DataFrame, *grouped_key:List[str]):
    return (
        df.groupBy(*grouped_key)
        .agg(
            F.count("*").alias("total_orders"),
            F.sum("total_amount").alias("ordered_amount"),
            F.count(
                F.when(F.col("status") == "APPROVED", 1)
            ).alias("approved_order_count"),
            F.count(
                F.when(F.col("status") == "DRAFT", 1)
            ).alias("draft_order_count"),
            
        )
    )
try:

    # A1: Read source data

    # A2: Overall procurement KPIs

    # A3: Supplier KPI report

    # A4: Department KPI report

    # A5: Supplier-department aggregation

    # A6: Monthly procurement report

    # A7: Conditional aggregation

    # A8: Supplier contribution percentage

    # A9: Primary key validation

    # A10: Reusable aggregation function

    pass

finally:

    spark.stop()