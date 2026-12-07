from pathlib import Path
from pyspark.sql import SparkSession
from pyspark.sql.functions import col

# 1. identify project root
PROJECT_ROOT = Path(__file__).resolve().parents[2]

# 2. Locate source file
parquet_path = (PROJECT_ROOT / "data" / "format_comparison" / "purchase_orders.parquet")

if not parquet_path.is_file():
    raise FileNotFoundError(parquet_path)

# 3. Create spark session

spark = (
    SparkSession.builder
    .appName("P2P Spark Fundamentals")
    .master("local[2]")
    .getOrCreate()
)

spark.sparkContext.setLogLevel("WARN")

try:
    # 4. Read Parquet data
    po_df = spark.read.parquet(
        parquet_path.as_posix()
    )

    # 5. Display records
    po_df.show(5, truncate=False)

    # 6. Display Schema
    po_df.printSchema()

    #. 7. Count records
    print("Total records:", po_df.count())

    # Display 10 purchase orders
    po_df.show(10, truncate=False)

    # Display all column names
    print(po_df.columns)

    # Print the Spark version
    print(spark.version)

    # Select only po_id, supplier_id and total_amount
    po_selected_df = (
        po_df.select(
            "po_id",
            "supplier_id",
            "total_amount"
        )
    ).show()

    # Display orders with total amount greater than ₹50,000
    po_filtered_df = (
        po_df.filter(
            col("total_amount") > 50000
        )
    ).show()

    # Count orders with total amount greater than ₹50,000
    po_counter_df = (
        po_df.filter(
            col("total_amount") > 50000
        )
    ).count()

    print(po_counter_df)

finally:
    # 8. Release spark resources
    spark.stop()