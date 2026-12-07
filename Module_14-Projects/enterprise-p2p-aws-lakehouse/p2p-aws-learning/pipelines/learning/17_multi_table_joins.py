import json

from pyspark.sql import SparkSession
from pyspark.sql import functions as F
from pyspark.errors import AnalysisException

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
        .appName("P2P Multi Table Joins")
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
            "suppliers",
            "departments",
            "items"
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

        suppliers_df = datasets["suppliers"]

        departments_df = datasets["departments"]

        items_df = datasets["items"]

        print("PASS: All five datasets validated")

        # Add subsequent practical implementations here.

        print("\nPRACTICAL 2: AMBIGUOUS COLUMNS")

        ambiguous_df = pol_df.join(
            items_df,
            on="item_id",
            how="left"
)

        print(ambiguous_df.columns)

        try:

            ambiguous_df.select("item_name").show()

        except AnalysisException as error:

            if "AMBIGUOUS_REFERENCE" not in str(error):

                raise

            print("PASS: Ambiguous column error detected")

        else:

            raise AssertionError(
                "Expected an ambiguous column error"
            )

        resolved_df = (
            pol_df.alias("pol")
            .join(
                items_df.alias("i"),
                F.col("pol.item_id") == F.col("i.item_id"),
                "left"
            )
            .select(
                F.col("pol.po_line_id"),
                F.col("pol.item_id"),
                F.col("pol.item_name").alias("transaction_item_name"),
                F.col("i.item_name").alias("master_item_name")
            )
        )

        resolved_df.show(5, truncate=False)

        assert resolved_df.count() == pol_df.count()

        print("PASS: Column ambiguity resolved")

        print("\nPRACTICAL 3: MULTI-TABLE JOIN")

        procurement_detail_df = (

            pol_df.alias("pol")

            .join(
                po_df.alias("po"),

                F.col("pol.po_id") == F.col("po.po_id"),

                "left"
            )

            .join(
                suppliers_df.alias("s"),

                F.col("po.supplier_id") == F.col("s.supplier_id"),

                "left"
            )

            .join(
                departments_df.alias("d"),

                F.col("po.department_id") == F.col("d.department_id"),

                "left"
            )

            .join(
                items_df.alias("i"),

                F.col("pol.item_id") == F.col("i.item_id"),

                "left"
            )

            .select(

                F.col("pol.po_line_id"),

                F.col("pol.po_id"),

                F.col("pol.line_number"),

                F.col("po.order_date"),

                F.col("po.supplier_id"),

                F.col("s.supplier_name"),

                F.col("po.department_id"),

                F.col("d.department_name"),

                F.col("pol.item_id"),

                F.col("i.item_code"),

                F.col("i.item_name"),

                F.col("i.item_category"),

                F.col("i.unit_of_measure"),

                F.col("pol.quantity"),

                F.col("pol.unit_price"),

                (
                    F.col("pol.quantity")
                    * F.col("pol.unit_price")
                ).cast("decimal(24,2)").alias("line_amount"),

                F.col("po.status")
            )
        )

        procurement_detail_df.show(
            5,
            truncate=False,
            vertical=True
        )

        procurement_detail_df.printSchema()

        print("\nPRACTICAL 4: GRAIN VALIDATION")

        source_line_count = pol_df.count()

        detail_count = procurement_detail_df.count()

        unique_line_count = procurement_detail_df.agg(
            F.countDistinct("po_line_id").alias("unique_lines")
        ).first()["unique_lines"]


        print("Source line count:", source_line_count)

        print("Joined line count:", detail_count)

        print("Unique line IDs:", unique_line_count)


        assert source_line_count == detail_count

        assert detail_count == unique_line_count

        print("PASS: Purchase order line grain preserved")

        missing_information_df = (
            procurement_detail_df.filter(

                F.col("order_date").isNull()

                | F.col("supplier_name").isNull()

                | F.col("department_name").isNull()

                | F.col("item_code").isNull()

                | F.col("item_name").isNull()
            )
        )

        missing_count = missing_information_df.count()

        print("Missing enrichment records:", missing_count)

        if missing_count > 0:

            missing_information_df.show(
                10,
                truncate=False
            )

            raise ValueError(
                "Missing required procurement information"
            )

        print("PASS: No missing enrichment information")

        invalid_financial_df = (
            procurement_detail_df.filter(

                F.col("quantity").isNull()

                | F.col("unit_price").isNull()

                | F.col("line_amount").isNull()

                | (F.col("quantity") <= 0)

                | (F.col("unit_price") <= 0)

                | (F.col("line_amount") <= 0)
            )
        )

        invalid_financial_count = invalid_financial_df.count()

        print(
            "Invalid financial records:",
            invalid_financial_count
        )

        if invalid_financial_count > 0:

            invalid_financial_df.show(10, truncate=False)

            raise ValueError(
                "Invalid procurement financial records"
            )

        print("PASS: Financial data quality validated")

        print("\nPRACTICAL 5: FINANCIAL RECONCILIATION")

        source_amount = pol_df.agg(

            F.sum(
                (
                    F.col("quantity")
                    * F.col("unit_price")
                ).cast("decimal(24,2)")
            ).alias("amount")

        ).first()["amount"]


        detail_amount = procurement_detail_df.agg(

            F.sum("line_amount").alias("amount")

        ).first()["amount"]


        assert source_amount is not None

        assert detail_amount is not None

        amount_difference = (
            detail_amount - source_amount
        )


        print("Source line amount:", source_amount)

        print("Enriched line amount:", detail_amount)

        print("Financial difference:", amount_difference)


        assert source_amount == detail_amount

        print("PASS: Line-level financial reconciliation")

        print("\nPRACTICAL 6: ITEM CATEGORY REPORT")

        category_summary_df = (

            procurement_detail_df

            .groupBy("item_category")

            .agg(

                F.count("*")
                .alias("line_count"),

                F.countDistinct("po_id")
                .alias("purchase_order_count"),

                F.sum("line_amount")
                .alias("ordered_amount")
            )

            .orderBy(
                F.col("ordered_amount").desc()
            )
        )

        category_summary_df.show(
            truncate=False
        )

        category_controls = category_summary_df.agg(

            F.sum("line_count")
            .alias("total_lines"),

            F.sum("ordered_amount")
            .alias("total_amount")

        ).first()


        assert category_controls["total_lines"] == source_line_count

        assert category_controls["total_amount"] == source_amount


        print("PASS: Category report reconciled")

        print("\nPASS: Session 9.3.4 implementation validated")

    finally:

        spark.stop()


if __name__ == "__main__":

    main()