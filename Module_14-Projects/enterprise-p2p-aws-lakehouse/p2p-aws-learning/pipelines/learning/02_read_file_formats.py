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
    # 5. Read CSV

    csv_df = (
        spark.read
        .format("csv")
        .option("header", True)
        .option("inferSchema", True)
        .load(csv_path.as_posix())
    )


    # 6. Read JSON (Assumes redular JSON array)

    json_df = (
        spark.read
        .format("json")
        .option("multiline", True)
        .load(json_path.as_posix())
    )


    # 7. Read parquet

    parquet_df = (
        spark.read
        .format("parquet")
        .load(parquet_path.as_posix())
    )


    # 8. Store DataFrames in a dictionary

    datasets = {
        "CSV": csv_df,
        "JSON": json_df,
        "Parquet": parquet_df
    }


    # 9. Inspect each DataFrame

    record_counts = {}

    for file_format, df in datasets.items():
        print(f"\n{'=' * 50}")
        print(f"FILE FORMAT: {file_format}")
        print("=" * 50)

        df.show(5, truncate=False)

        df.printSchema()

        record_count = df.count()

        record_counts[file_format] = record_count

        print("Total records:", record_count)

        print("Columns:", df.columns)


    # 10. Validate record counts

    print("\nRECORD COUNT COMPARISON")

    for file_format, count in record_counts.items():

        print(f"{file_format}: {count}")


    if len(set(record_counts.values())) == 1:

        print("PASS: All record counts match.")

    else:

        raise ValueError(
            "FAIL: Record counts do not match."
        )


finally:

    # 11. Release Spark resources

    spark.stop()    
        