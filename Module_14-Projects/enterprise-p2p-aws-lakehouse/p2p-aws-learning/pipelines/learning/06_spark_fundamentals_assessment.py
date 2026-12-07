from pathlib import Path
from decimal import Decimal

from pyspark.sql import SparkSession, DataFrame
from pyspark.sql import functions as F
from pyspark.sql.types import (
    IntegerType,
    DecimalType,
    DateType,
    StringType,
    StructType,
    StructField
)


PROJECT_ROOT = Path(__file__).resolve().parents[2]

PARQUET_PATH = (
    PROJECT_ROOT
    / "data"
    / "format_comparison"
    / "purchase_orders.parquet"
)


spark = (
    SparkSession.builder
    .appName("P2P Spark Fundamentals Assessment")
    .master("local[2]")
    .config("spark.sql.ansi.enabled", "true")
    .getOrCreate()
)

spark.sparkContext.setLogLevel("WARN")

po_schema = StructType([
    StructField("po_id", IntegerType(), False),
    StructField("supplier_id", IntegerType(), False),
    StructField("department_id", IntegerType(), False),
    StructField("order_date", DateType(), False),
    StructField("total_amount", DecimalType(12,2), False),
    StructField("status", StringType(), False)
])

def standardize_schema(df:DataFrame, targetSchema: StructType) -> DataFrame:
    return (
        df.select(*[
            F.col(field.name).cast(field.datatype).alias(field.name)
            for field in targetSchema.fields
        ])
    )

try:

    # A1: Read source data
    po_df = (
        spark.read
        .format("parquet")
        .load(PARQUET_PATH.as_posix())
    )
    print("Read source data")
    po_df.show(5, truncate=False)
    print("="*50)

    # A2: Standardize schema
    
    po_df = (
        po_df.select(
            F.col("po_id").cast(IntegerType()),
            F.col("supplier_id").cast(IntegerType()),
            F.col("department_id").cast(IntegerType()),
            F.col("order_date").cast(DateType()),
            F.col("total_amount").cast(DecimalType(12,2)),
            F.col("status").cast(StringType())
        )
    )
    print("Schema after standardize")
    po_df.printSchema()
    print("="*50)

    # A3: Perform data quality checks
    print("data quality check starts")
    nulls_counts = po_df.select(*[
        F.count(
            F.when(F.col(field.name).isNull(), 1)
        ).alias(field.name)

        for field in po_schema.fields
    ]).first().asDict()

    required_column_nulls = sum(nulls_counts.values())

    if required_column_nulls > 0:
        raise ValueError(
            f"unexpected null values for {nulls_counts}"
        )

    unique_po = (
        po_df.select(
            "po_id"
        ).distinct()
    ).count()

    total_source_records = (
        po_df.count()
    )

    duplicate_po_id_occurances = total_source_records - unique_po
    if duplicate_po_id_occurances > 0:
        raise ValueError(
            "duplicate records occured for pp_id"
        )

    invalid_amount = (
        po_df.filter(
            F.col("total_amount") <= 0
        )
    ).count()

    if invalid_amount > 0:
        raise ValueError(
            "invalid total order amount"
        )

    print("successfully completed the data quality check")
    print("="*50)

    # A4: Filter approved high-value orders
    approaved_po = (
        po_df.filter(
            F.col("total_amount") > 50000
        )
    )

    print("10 approved high value orders mentioned below.......")
    approaved_po.show(10, truncate=False)
    print("="*50)

    # A5: Classify purchase orders
    order_categories_df = (
        po_df.withColumn(
            "order_category",
            F.when(F.col("total_amount") >= 100000, 'HIGH')
            .when(F.col("total_amount") >= 50000, 'MEDIUM')
            .otherwise("LOW")
        )
    )
    print("10 classified orders mentioned below.......")
    order_categories_df.show(10)
    print("="*50)

    # A6: Calculate estimated discount
    net_ordered_amount = (
        po_df.withColumn(
            "amount_after_discount",
            F.col("total_amount") - F.col("total_amount") * 0.05
        )
    )

    print("10 orders after discount .......")
    net_ordered_amount.show(10)
    print("="*50)

    # A7: Find top 10 purchase orders
    top_ten_orders_df = (
        po_df.orderBy(
            F.col("total_amount").desc(),
            F.col("order_date").desc()
        ).limit(10)
    )

    print("top 10 orders .......")
    top_ten_orders_df.show()
    print("="*50)


    # A8: Generate supplier summary
    supplier_summary_df = (
        po_df.groupBy(
            "supplier_id"
        ).agg(
            F.count("*").alias("order_count"),
            F.sum("total_amount").alias("ordered_amount")
        ).orderBy(
            "supplier_id",
            F.col("order_count").desc(),
            F.col("ordered_amount").desc()
        )
    )
    print("10 suppliers summary .......")
    supplier_summary_df.show(10)
    print("="*50)

    # A9: Perform reconciliation
    total_suppliers_count = (
        po_df.select(
            "supplier_id"
        ).distinct()
    ).count()


    # A10: Create reusable transformation function

    pass


finally:

    spark.stop()