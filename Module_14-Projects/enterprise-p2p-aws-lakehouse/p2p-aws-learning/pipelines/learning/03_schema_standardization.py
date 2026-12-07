from pathlib import Path

from pyspark.sql import SparkSession
from pyspark.sql import functions as F

from pyspark.sql.types import (
    StructType,
    StructField,
    IntegerType,
    StringType,
    DecimalType,
    DateType
)


# 1. Define project path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
 
DATA_DIR = PROJECT_ROOT / "data" / "format_comparison"

csv_path = DATA_DIR / "purchase_orders.csv"
json_path = DATA_DIR / "purchase_orders.json"
parquet_path = DATA_DIR / "purchase_orders.parquet"

# 2. Validate source files

for path in [csv_path, json_path, parquet_path]:
    if not path.is_file():
        raise FileNotFoundError(path)


# 3. Create SparkSession

spark = (
    SparkSession.builder
    .appName("P2P Schema Standardization")
    .master("local[2]")
    .config("spark.sql.ansi.enabled", "true")
    .getOrCreate()
)

spark.sparkContext.setLogLevel("WARN")

# 4. Define target schema

po_schema = StructType([
    StructField("po_id", IntegerType(), False),
    StructField("supplier_id", IntegerType(), False),
    StructField("department_id", IntegerType(), False),
    StructField("order_date", DateType(), False),
    StructField("total_amount", DecimalType(12, 2), False),
    StructField("status", StringType(), False)
])

# 5. Reusable schema standardization function

def standardize_schema(df, target_schema):
    return df.select(*[
        F.col(field.name).cast(field.dataType).alias(field.name)

        for field in target_schema.fields
    ])

try:

    # 6. Read CSV using explicit schema

    csv_df = (
        spark.read
        .format("csv")
        .option("header", True)
        .option("dateFormat", "yyyy-MM-dd")
        .option("mode", "FAILFAST")
        .option("enforceSchema", False)
        .schema(po_schema)
        .load(csv_path.as_posix())
    )

    # 7. Read JSON and standardization schema

    json_raw_df = (
        spark.read
        .option("multiline", True)
        .option("mode", "FAILFAST")
        .json(json_path.as_posix())
    )

    json_df = standardize_schema(
        json_raw_df,
        po_schema
    )

    # 8. Read Parquet and standardize schema

    parquet_raw_df = spark.read.parquet(
        parquet_path.as_posix()
    )

    parquet_df = standardize_schema(
        parquet_raw_df,
        po_schema
    )

    # 9. Store standardized DataFrames

    datasets = {
        "CSV": csv_df,
        "JSON": json_df,
        "Parquet": parquet_df
    }

    record_counts = {}
    financial_totals = {}

    # 10. Validate every DataFrame

    for file_format, df in datasets.items():
        print(f"\n{'=' * 50}")
        print(f"DATASET: {file_format}")
        print("=" * 50)

        df.printSchema()

        # Validate column names and data types
        
        expected_types = [
            (field.name, field.dataType.simpleString())
            for field in po_schema.fields
        ]

        if df.dtypes != expected_types:
            raise ValueError(
                f"Schema mismatch: {file_format}"
            )

        # Count records

        record_counts[file_format] = df.count()

        # Check required columns for nulls 

        null_counts = df.select(*[
            F.count(
                F.when(F.col(field.name).isNull(), 1)
            ).alias(field.name)

            for field in po_schema.fields
        ]).first().asDict()

        print("Null counts:", null_counts)

        if any(null_counts.values()):
            raise ValueError(
                f"Unexpected null values: {file_format}"
            )

        # Validate positive purchase order amounts

        invalid_amount_count = df.filter(
            F.col("total_amount") <= 0
        ).count()

        if invalid_amount_count > 0:
            raise ValueError(
                f"Invalid PO amounts: {file_format}"
            )

        # Calculate total financial amount

        total_amount = df.agg(
            F.sum("total_amount").alias("total_amount")
        ).first()["total_amount"]

        financial_totals[file_format] = total_amount

        print("Record count:", record_counts[file_format])
        print("Total amount:", total_amount)


    # 11. Reconcile record counts

    print("\nRECORD COUNTS:", record_counts)

    if set(record_counts.values()) != {20214}:
        raise ValueError("Unexpected record counts")

    print("PASS: Record counts match expected snapshot")


    # 12. Reconcile financial totals

    print("\nFINANCIAL TOTALS:", financial_totals)

    if len(set(financial_totals.values())) != 1:
        raise ValueError("Financial totals do not match")

    print("PASS: Financial totals match")


finally:
    spark.stop()