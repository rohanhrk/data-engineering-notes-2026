from decimal import Decimal

from pyspark.sql.types import (
    StructType,
    StructField,
    IntegerType,
    StringType,
    DecimalType
)

from pyspark.sql import SparkSession, functions as F

spark = (
    SparkSession.builder
    .appName("P2P Grouped Aggregations")
    .master("local[2]")
    .config("spark.sql.ansi.enabled", "true")
    .getOrCreate()
)

spark.sparkContext.setLogLevel("WARN")

test_schema = StructType([
    StructField("po_id", IntegerType(), True),

    StructField("supplier_id", IntegerType(), True),

    StructField(
        "total_amount",
        DecimalType(12, 2),
        True
    ),

    StructField("status", StringType(), True)
])


test_df = spark.createDataFrame(
    [
        (101, 1, Decimal("50000.00"), "APPROVED"),
        (102, 2, None, "DRAFT"),
        (103, 1, Decimal("25000.00"), None),
        (104, None, Decimal("75000.00"), "APPROVED"),
        (105, 3, None, None)
    ],
    schema=test_schema
)

test_df.show()

null_summary_df = test_df.agg(
    F.count("*").alias("total_rows"),

    F.count("total_amount").alias("non_null_amounts"),

    F.countDistinct("supplier_id").alias("unique_suppliers"),

    F.sum("total_amount").alias("total_amount"),

    F.avg("total_amount").alias("average_amount"),

    F.min("total_amount").alias("minimum_amount"),

    F.max("total_amount").alias("maximum_amount")
)

null_summary_df.show(truncate=False)

missing_amount_df = test_df.filter(
    F.col("total_amount").isNull()
)

missing_amount_df.show()

print(
    "Missing amount records:",
    missing_amount_df.count()
)

valid_amount_df = test_df.filter(
    F.col("total_amount").isNotNull()
)

valid_amount_df.show()

filled_df = test_df.fillna({
    "status": "UNKNOWN"
})

filled_df.show()

filled_df = test_df.fillna({
    "status": "UNKNOWN",
    "supplier_id": -1
})

coalesced_df = test_df.withColumn(
    "reporting_status",

    F.coalesce(
        F.col("status"),
        F.lit("UNKNOWN")
    )
)

coalesced_df.show()


complete_df = test_df.dropna()

complete_df.show()

valid_df = test_df.dropna(
    subset=[
        "supplier_id",
        "total_amount"
    ]
)

valid_df.show()

invalid_condition = (
    F.col("supplier_id").isNull()
    |
    F.col("total_amount").isNull()
    |
    (F.col("total_amount") <= 0)
)

invalid_df = test_df.filter(
    invalid_condition
)

valid_df = test_df.filter(
    ~invalid_condition
)

print("VALID RECORDS")

valid_df.show()

print("INVALID RECORDS")

invalid_df.show()

invalid_df = invalid_df.withColumn(
    "rejection_reason",

    F.when(
        F.col("supplier_id").isNull(),
        "MISSING_SUPPLIER"
    )
    .when(
        F.col("total_amount").isNull(),
        "MISSING_AMOUNT"
    )
    .when(
        F.col("total_amount") <= 0,
        "INVALID_AMOUNT"
    )
    .otherwise("UNKNOWN_ERROR")
)

invalid_df.show(truncate=False)

source_count = test_df.count()

valid_count = valid_df.count()

invalid_count = invalid_df.count()

assert source_count == (
    valid_count + invalid_count
)

print("Source records:", source_count)

print("Valid records:", valid_count)

print("Invalid records:", invalid_count)

print("PASS: Record completeness validated")