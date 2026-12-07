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
        .appName("P2P Join Cardinality")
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

        required_tables = [
            "purchase_order_headers",
            "purchase_order_lines",
            "invoices"
        ]

        datasets = {}

        for table_name in required_tables:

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

        invoices_df = datasets["invoices"]

        print("PASS: Required datasets validated")

        # Add remaining practical implementations here.

        print("\nPRACTICAL 2: JOIN CARDINALITY")

        line_counts_df = (
            pol_df
            .groupBy("po_id")
            .agg(
                F.count("*").alias("line_count")
            )
        )

        line_counts_df.orderBy(
            F.col("line_count").desc()
        ).show(10)

        line_distribution_df = (
            line_counts_df
            .groupBy("line_count")
            .agg(
                F.count("*").alias("purchase_order_count")
            )
            .orderBy("line_count")
        )

        line_distribution_df.show()

        po_line_cardinality_df = (
            po_df
            .select("po_id")
            .join(
                line_counts_df,
                on="po_id",
                how="left"
            )
            .fillna(0, subset=["line_count"])
        )

        po_line_cardinality_df.groupBy(
            "line_count"
        ).count().orderBy("line_count").show()

        cardinality_controls = (
            po_line_cardinality_df.agg(

                F.count("*").alias("purchase_orders"),

                F.sum("line_count").alias("total_lines"),

                F.avg("line_count").alias("average_lines"),

                F.max("line_count").alias("maximum_lines")

            ).first()
        )

        print(cardinality_controls)

        assert cardinality_controls["purchase_orders"] == 20214

        assert cardinality_controls["total_lines"] == 40831

        print("PASS: PO line cardinality validated")

        print("\nPRACTICAL 3: HEADER DOUBLE COUNTING")

        correct_header_amount = po_df.agg(
            F.sum("total_amount").alias("amount")
        ).first()["amount"]

        print(
            "Correct header amount:",
            correct_header_amount
        )

        header_line_df = (
            po_df.alias("po")
            .join(
                pol_df.alias("pol"),

                F.col("po.po_id") == F.col("pol.po_id"),

                "left"
            )
            .select(
                F.col("po.po_id"),
                F.col("pol.po_line_id"),

                F.col("po.total_amount")
                .alias("header_amount"),

                (
                    F.col("pol.quantity")
                    * F.col("pol.unit_price")
                ).cast("decimal(24,2)")
                .alias("line_amount")
            )
        )

        header_line_df.show(10, truncate=False)

        header_line_df.filter(
            F.col("po_id") == 100
        ).show(truncate=False)

        incorrect_header_amount = header_line_df.agg(

            F.sum("header_amount").alias("amount")

        ).first()["amount"]


        financial_inflation = (
            incorrect_header_amount
            - correct_header_amount
        )


        inflation_percentage = (
            financial_inflation
            / correct_header_amount
            * 100
        )


        print("Original PO count:", po_df.count())

        print("Joined row count:", header_line_df.count())

        print("Correct header amount:", correct_header_amount)

        print("Incorrect header amount:", incorrect_header_amount)

        print("Financial inflation:", financial_inflation)

        print(
            f"Inflation percentage: "
            f"{inflation_percentage:.2f}%"
        )

        assert incorrect_header_amount > correct_header_amount

        print("PASS: Header double counting demonstrated")

        print("\nPRACTICAL 4: PRE-AGGREGATION")

        line_summary_df = (
            pol_df
            .groupBy("po_id")
            .agg(

                F.count("*").alias("line_count"),

                F.sum(
                    (
                        F.col("quantity")
                        * F.col("unit_price")
                    ).cast("decimal(24,2)")
                ).alias("line_total")
            )
        )

        line_summary_df.show(5)

        po_summary_df = (
            po_df
            .join(
                line_summary_df,
                on="po_id",
                how="left"
            )
            .select(
                "po_id",
                "supplier_id",
                "department_id",
                "total_amount",
                "line_count",
                "line_total"
            )
        )

        po_summary_df.show(5, truncate=False)

        summary_controls = po_summary_df.agg(

            F.count("*").alias("records"),

            F.countDistinct("po_id").alias("unique_orders"),

            F.sum("total_amount").alias("header_amount"),

            F.sum("line_total").alias("line_amount")

        ).first()


        print(summary_controls)


        assert summary_controls["records"] == 20214

        assert summary_controls["unique_orders"] == 20214

        assert summary_controls["header_amount"] == Decimal(
            "1886117000.00"
        )

        assert summary_controls["line_amount"] == Decimal(
            "1886166000.00"
        )

        print("PASS: Pre-aggregation prevents double counting")


        print("\nPRACTICAL 5: HEADER-LINE RECONCILIATION")

        reconciliation_df = (
            po_summary_df

            .withColumnRenamed(
                "total_amount",
                "header_amount"
            )

            .withColumn(
                "difference",

                F.col("line_total")
                - F.col("header_amount")
            )

            .withColumn(
                "reconciliation_status",

                F.when(
                    F.col("line_count").isNull(),
                    "MISSING_LINES"
                )

                .when(
                    F.col("header_amount").isNull()
                    | F.col("line_total").isNull(),
                    "MISSING_AMOUNT"
                )

                .when(
                    F.col("difference") == 0,
                    "MATCHED"
                )

                .otherwise("AMOUNT_MISMATCH")
            )
        )

        reconciliation_df.show(5, truncate=False)

        exceptions_df = reconciliation_df.filter(
            F.col("reconciliation_status") != "MATCHED"
        )

        exceptions_df.select(

            "po_id",

            "header_amount",

            "line_count",

            "line_total",

            "difference",

            "reconciliation_status"

        ).show(20, truncate=False)

        reconciliation_df.groupBy(
            "reconciliation_status"
        ).agg(

            F.count("*").alias("order_count"),

            F.sum("header_amount").alias("header_amount"),

            F.sum("line_total").alias("line_amount"),

            F.sum("difference").alias("net_difference")

        ).show(truncate=False)

        difference_summary = reconciliation_df.agg(

            F.sum(

                F.coalesce(
                    F.col("line_total"),
                    F.lit(Decimal("0.00"))
                )
                - F.col("header_amount")

            ).alias("net_difference"),

            F.sum(

                F.abs(
                    F.coalesce(
                        F.col("line_total"),
                        F.lit(Decimal("0.00"))
                    )
                    - F.col("header_amount")
                )

            ).alias("absolute_difference"),

            F.count(
                F.when(
                    F.col("reconciliation_status") != "MATCHED",
                    1
                )
            ).alias("exception_count")

        ).first()

        print("Net difference:", difference_summary["net_difference"])

        print(
            "Absolute difference:",
            difference_summary["absolute_difference"]
        )

        print(
            "Exception count:",
            difference_summary["exception_count"]
        )

    finally:

        spark.stop()


if __name__ == "__main__":

    main()