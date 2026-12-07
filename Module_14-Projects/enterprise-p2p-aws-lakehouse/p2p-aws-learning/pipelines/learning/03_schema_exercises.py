from pyspark.sql.types import (
    StructType,
    StructField,
    StringType,
    IntegerType,
    DecimalType,
    DateType
)

from pyspark.sql import functions as F
from pyspark.sql import SparkSession
from pathlib import Path

spark = (
    SparkSession.builder
    .appName("P2P Schema Excercise")
    .master("local[2]")
    .config("spark.sql.ansi.enabled", "true")
    .getOrCreate()
)

# 1. Define a schema for suppliers containing supplier_id, supplier_name and city

suppliers_schema = StructType([
    StructField("supplier_id", IntegerType(), False),
    StructField("supplier_name", StringType(), False),
    StructField("city", StringType(), False)
])


# 2. Define a schema for PO lines containing po_line_id, po_id, line_number, quantity and unit_price

purchase_order_lines_schema = StructType([
    StructField("po_line_id", IntegerType(), False),
    StructField("po_id", IntegerType(), False),
    StructField("quantity", IntegerType(), False),
    StructField("unit_price", DecimalType(12, 2), False)
])

# 3. Read the purchase order JSON and convert only total_amount into Decimal(12,2)

PROJECT_ROOT = Path(__file__).resolve().parents[2]

po_json_path = PROJECT_ROOT / "data" / "format_comparison" / "purchase_orders.json"

po_json_read_df = (
    spark.read
    .format("json")
    .option("multiline", True)
    .load(po_json_path.as_posix())
)

po_json_read_df.show(5, truncate=False)
po_json_read_df.printSchema()

po_json_read_df = (
    po_json_read_df.withColumn(
        "total_amount",
        F.col("total_amount").cast(DecimalType(12, 2))
    )
)

po_json_read_df.printSchema()

# 4. Convert JSON order_date from String to Date
po_json_read_df = (
    po_json_read_df.withColumn(
        "order_date",
        F.col("order_date").cast(DateType())
    )
)

po_json_read_df.printSchema()

# 5. Display all records where supplier_id is NULL
invalid_supplier_id = (
    po_json_read_df.filter(
        F.col("supplier_id").isNull()
    )
)

invalid_supplier_id.show(truncate=False)

# 6. Count records with NULL or non-positive total_amount

invalids_count = (
    po_json_read_df.filter(
        (F.col("total_amount").isNull())
        & (F.col("total_amount") < 0)
    )
).count()

print(invalids_count)

# 7. Calculate the total PO amount from Parquet
