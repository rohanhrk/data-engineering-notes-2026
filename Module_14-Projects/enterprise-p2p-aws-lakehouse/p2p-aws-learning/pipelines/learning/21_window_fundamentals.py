import json
from decimal import Decimal

from pyspark.sql import SparkSession
from pyspark.sql import functions as F
from pyspark.sql.window import Window

from join_dataset_utils import (
    DATA_DIR,
    SCHEMAS,
    PRIMARY_KEYS,
    load_dataset,
    validate_dataset
)


def main():

    spark = (
        SparkSession.builder
        .appName("P2P Window Fundamentals")
        .master("local[2]")
        .config("spark.sql.ansi.enabled", "true")
        .config("spark.sql.shuffle.partitions", "4")
        .getOrCreate()
    )

    spark.sparkContext.setLogLevel("WARN")

    try:

        with (DATA_DIR / "manifest.json").open(
            encoding="utf-8"
        ) as file:

            manifest = json.load(file)

        table_name = "purchase_order_headers"

        po_df = load_dataset(
            spark,
            table_name,
            SCHEMAS[table_name]
        )

        result = validate_dataset(
            po_df,
            PRIMARY_KEYS[table_name],
            manifest["datasets"][table_name]["record_count"]
        )

        print(result)

        print("PASS: Source dataset validated")

        # Add subsequent implementations here.

    finally:

        spark.stop()


if __name__ == "__main__":

    main()