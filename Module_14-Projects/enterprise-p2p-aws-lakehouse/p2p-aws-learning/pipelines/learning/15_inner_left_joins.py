import json

from pyspark.sql import SparkSession
from pyspark.sql import functions as F

# See the reusable module setup below.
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
        .appName("P2P Inner and Left Joins")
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

        datasets = {}

        for table_name in [
            "purchase_order_headers",
            "suppliers",
            "departments"
        ]:

            df = load_dataset(
                spark,
                table_name,
                SCHEMAS[table_name]
            )

            validate_dataset(
                df,
                PRIMARY_KEYS[table_name],
                manifest["datasets"][table_name]["record_count"]
            )

            datasets[table_name] = df

        po_df = datasets["purchase_order_headers"]

        suppliers_df = datasets["suppliers"]

        departments_df = datasets["departments"]

        # Inner join

        inner_df = po_df.join(
            suppliers_df,
            on="supplier_id",
            how="inner"
        )

        # Left join

        left_df = po_df.join(
            suppliers_df,
            on="supplier_id",
            how="left"
        )

        # Enrich with department information

        enriched_df = (
            left_df
            .join(
                departments_df,
                on="department_id",
                how="left"
            )
            .select(
                "po_id",
                "supplier_id",
                "supplier_name",
                "department_id",
                "department_name",
                "order_date",
                "total_amount",
                "status"
            )
        )

        enriched_df.show(10, truncate=False)

        # Validate financial consistency

        for name, df in {
            "SOURCE": po_df,
            "INNER_JOIN": inner_df,
            "LEFT_JOIN": left_df,
            "ENRICHED": enriched_df
        }.items():

            result = df.agg(
                F.count("*").alias("records"),
                F.sum("total_amount").alias("amount")
            ).first()

            print(name, result)

        source = po_df.agg(
            F.count("*").alias("records"),
            F.sum("total_amount").alias("amount")
        ).first()

        target = enriched_df.agg(
            F.count("*").alias("records"),
            F.sum("total_amount").alias("amount"),
            F.countDistinct("po_id").alias("unique_orders")
        ).first()

        assert source["records"] == target["records"]

        assert source["amount"] == target["amount"]

        assert target["records"] == target["unique_orders"]

        # Identify unmatched master data

        missing_master_df = enriched_df.filter(
            F.col("supplier_name").isNull()
            | F.col("department_name").isNull()
        )

        missing_count = missing_master_df.count()

        print("Missing master records:", missing_count)

        assert missing_count == 0

        print("PASS: Purchase order enrichment validated")

    finally:

        spark.stop()


if __name__ == "__main__":

    main()