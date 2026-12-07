import json
from decimal import Decimal

from pyspark.sql import SparkSession
from pyspark.sql import functions as F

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
        .appName("P2P Financial Reconciliation")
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

        for table_name in SCHEMAS:

            df = load_dataset(
                spark,
                table_name,
                SCHEMAS[table_name]
            )

            result = validate_dataset(
                df,
                PRIMARY_KEYS[table_name],
                manifest["datasets"][table_name]["record_count"]
            )

            datasets[table_name] = df

            print(table_name, result)

        po_df = datasets["purchase_order_headers"]

        pol_df = datasets["purchase_order_lines"]

        receipts_df = datasets["goods_receipts"]

        invoices_df = datasets["invoices"]

        payments_df = datasets["payments"]

        items_df = datasets["items"]

        print("PASS: All source datasets validated")

        # Add remaining practical implementations here.
        print("\nPRACTICAL 2: PO LINE AGGREGATION")

        line_summary_df = (

            pol_df

            .groupBy("po_id")

            .agg(

                F.count("*")
                .alias("line_count"),

                F.sum(
                    (
                        F.col("quantity")
                        * F.col("unit_price")
                    ).cast("decimal(24,2)")
                ).alias("line_total")
            )
        )

        line_summary_df.show(5, truncate=False)

        used_uom_df = (

            pol_df

            .join(
                items_df.select(
                    "item_id",
                    "unit_of_measure"
                ),
                on="item_id",
                how="left"
            )

            .select("unit_of_measure")

            .distinct()
        )

        used_uom_df.show()

        uom_values = [
            row["unit_of_measure"]
            for row in used_uom_df.collect()
        ]

        assert uom_values == ["EA"], (
            f"Unexpected units of measure: {uom_values}"
        )

        ordered_quantity_df = (

            pol_df

            .groupBy("po_id")

            .agg(

                F.sum("quantity")
                .alias("ordered_quantity")
            )
        )

        line_controls = line_summary_df.agg(

            F.sum("line_count")
            .alias("total_lines"),

            F.sum("line_total")
            .alias("total_amount")

        ).first()

        assert line_controls["total_lines"] == 40831

        assert line_controls["total_amount"] == Decimal(
            "1886166000.00"
        )

        print("PASS: PO line aggregation validated")

        print("\nPRACTICAL 3: GOODS RECEIPTS")

        receipt_line_summary_df = (

            receipts_df

            .groupBy("po_line_id")

            .agg(

                F.count("*")
                .alias("receipt_count"),

                F.sum("received_quantity")
                .alias("received_quantity")
            )
        )

    finally:

        spark.stop()


if __name__ == "__main__":

    main()