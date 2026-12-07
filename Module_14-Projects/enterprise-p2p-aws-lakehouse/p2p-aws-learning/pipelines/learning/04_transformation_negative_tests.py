from pyspark.errors import AnalysisException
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

    # po_df.select("incorrect_column").show()

    test_df = spark.createDataFrame(
        [
            (1, 25000),
            (2, 50000),
            (3, 100000),
            (4, 150000)
        ],
        ["po_id", "total_amount"]
    )

    wrong_df = test_df.withColumn(
        "category",

        F.when(
            F.col("total_amount") >= 50000,
            "MEDIUM"
        )
        .when(
            F.col("total_amount") >= 100000,
            "HIGH"
        )
        .otherwise("LOW")
    )

    wrong_df.show()

except AnalysisException as error:

    print("PASS: Invalid column detected")
    print(error.getErrorClass())

else:

    raise AssertionError(
        "Expected invalid column error"
    )