from pathlib import Path
from pyspark.sql import SparkSession


# 1. Identify project root and data directory

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = (
    PROJECT_ROOT 
    / "data"
    / "format_comparison"
)


# 2. Define source file paths

csv_path = DATA_DIR / "purchase_orders.csv"
json_path = DATA_DIR / "purchase_orders.json"
parquet_path = DATA_DIR / "purchase_orders.parquet"


# 3. Validate source files

for file_path in [csv_path, json_path, parquet_path]:
    if not file_path.is_file():
        raise FileNotFoundError(
            f"Source file missing: {file_path}"
        )


# 4. Initialize Spark Session

spark = (
    SparkSession.builder
    .appName("P2P file format comparison")
    .master("local[2]")
    .getOrCreate()
)

spark.sparkContext.setLogLevel("WARN")

try:
    # 1. Read CSV without schema inference and display its schema

    csv_df = (
        spark.read
        .format("csv")
        .option("header", True)
        .option("inferSchema", False)
        .load(csv_path.as_posix())
    )

    csv_df.printSchema()

    # 2. Read CSV without header configuration and display five rows

    csv_df = (
        spark.read
        .format("csv")
        .option("inferSchema", False)
        .load(csv_path.as_posix())
    )
    
    csv_df.show(5, truncate=False)
finally:
    spark.stop()