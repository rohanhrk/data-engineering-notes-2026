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
        .appName("P2P Outer Semi Anti Joins")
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

        print("PASS: All eight source datasets validated")

        po_df = datasets["purchase_order_headers"]

        suppliers_df = datasets["suppliers"]

        invoices_df = datasets["invoices"]

        # Add subsequent implementations here.
        print("\nPRACTICAL 1: RIGHT OUTER JOIN")

        right_join_df = (
            po_df
            .join(
                suppliers_df,
                on="supplier_id",
                how="right"
            )
            .select(
                "supplier_id",
                "supplier_name",
                "po_id",
                "total_amount"
            )
        )

        right_join_df.show(5, truncate=False)

        unused_suppliers_df = (
            right_join_df
            .filter(F.col("po_id").isNull())
            .select(
                "supplier_id",
                "supplier_name"
            )
        )

        unused_suppliers_df.show()

        unused_supplier_count = unused_suppliers_df.count()

        print(
            "Suppliers without purchase orders:",
            unused_supplier_count
        )

        print("\nPRACTICAL 2: LEFT SEMI JOIN")

        invoiced_orders_df = po_df.join(
            invoices_df,
            on="po_id",
            how="left_semi"
        )

        invoiced_orders_df.show(5)

        invoiced_order_count = invoiced_orders_df.count()

        print(
            "Purchase orders with invoices:",
            invoiced_order_count
        )

        assert invoiced_orders_df.columns == po_df.columns

        assert invoiced_order_count <= po_df.count()

        assert invoiced_order_count == (
            invoiced_orders_df
            .select("po_id")
            .distinct()
            .count()
        )

        print("PASS: Semi join preserves PO grain")


        print("\nPRACTICAL 3: LEFT ANTI JOIN")

        uninvoiced_orders_df = po_df.join(
            invoices_df,
            on="po_id",
            how="left_anti"
        )

        uninvoiced_orders_df.show(5)

        uninvoiced_order_count = (
            uninvoiced_orders_df.count()
        )

        print(
            "Purchase orders without invoices:",
            uninvoiced_order_count
        )

        uninvoiced_orders_df.agg(
            F.count("*").alias("order_count"),
            F.sum("total_amount").alias("ordered_amount")
        ).show(truncate=False)


        source_count = po_df.count()

        print("\nDEBUG: Semi and Anti Join Reconciliation")

        print("Source count:", source_count)

        print("Invoiced order count:", invoiced_order_count)

        print("Uninvoiced order count:", uninvoiced_order_count)

        print(
            "Combined count:",
            invoiced_order_count + uninvoiced_order_count
        )

        print(
            "Difference:",
            source_count - (
                invoiced_order_count
                + uninvoiced_order_count
            )
        )
        assert source_count == (
            invoiced_order_count
            + uninvoiced_order_count
        )


        def get_total_amount(df):

            result = df.agg(
                F.sum("total_amount").alias("amount")
            ).first()["amount"]

            if result is None:

                return Decimal("0.00")

            return result


        source_amount = get_total_amount(po_df)

        invoiced_po_amount = get_total_amount(
            invoiced_orders_df
        )

        uninvoiced_po_amount = get_total_amount(
            uninvoiced_orders_df
        )


        assert source_amount == (
            invoiced_po_amount
            + uninvoiced_po_amount
        )

        print("Source count:", source_count)

        print("With invoices:", invoiced_order_count)

        print("Without invoices:", uninvoiced_order_count)

        print("Source amount:", source_amount)

        print("With invoices PO amount:", invoiced_po_amount)

        print("Without invoices PO amount:", uninvoiced_po_amount)

        print("PASS: Semi and anti join reconciliation")


        print("\nPRACTICAL 4: FULL OUTER JOIN")

        target_df = (
            po_df
            .filter(F.col("po_id") != 100)
            .withColumn(
                "total_amount",

                F.when(
                    F.col("po_id") == 102,
                    F.col("total_amount")
                    + F.lit(Decimal("500.00"))
                )
                .otherwise(F.col("total_amount"))
                .cast("decimal(12,2)")
            )
        )

        maximum_po_id = po_df.agg(
            F.max("po_id").alias("max_id")
        ).first()["max_id"]

        synthetic_po_id = maximum_po_id + 1

        extra_record_df = (
            po_df
            .filter(F.col("po_id") == 100)
            .withColumn(
                "po_id",
                F.lit(synthetic_po_id).cast("int")
            )
        )

        target_df = target_df.unionByName(
            extra_record_df
        )

        source_comparison_df = po_df.select(
            "po_id",
            F.col("total_amount").alias("source_amount"),
            F.lit(True).alias("source_present")
        )

        target_comparison_df = target_df.select(
            "po_id",
            F.col("total_amount").alias("target_amount"),
            F.lit(True).alias("target_present")
        )

        comparison_df = (
            source_comparison_df
            .join(
                target_comparison_df,
                on="po_id",
                how="full"
            )
            .withColumn(
                "reconciliation_status",

                F.when(
                    F.col("source_present").isNull(),
                    "EXTRA_IN_TARGET"
                )
                .when(
                    F.col("target_present").isNull(),
                    "MISSING_IN_TARGET"
                )
                .when(
                    ~F.col("source_amount").eqNullSafe(
                        F.col("target_amount")
                    ),
                    "AMOUNT_MISMATCH"
                )
                .otherwise("MATCHED")
            )
        )

        exceptions_df = comparison_df.filter(
            F.col("reconciliation_status") != "MATCHED"
        )

        exceptions_df.select(
            "po_id",
            "source_amount",
            "target_amount",
            "reconciliation_status"
        ).show(truncate=False)

        comparison_df.groupBy(
            "reconciliation_status"
        ).count().show()

        status_counts = {
            row["reconciliation_status"] : row["count"]
            for row in comparison_df.groupBy(
                "reconciliation_status"
            ).count().collect()
        }

        assert status_counts == {

            "MATCHED": source_count - 2,

            "MISSING_IN_TARGET": 1,

            "EXTRA_IN_TARGET": 1,

            "AMOUNT_MISMATCH": 1
        }

        assert exceptions_df.count() == 3

        assert target_df.count() == source_count

        assert get_total_amount(target_df) == (
            source_amount + Decimal("500.00")
        )

        print("PASS: Full outer reconciliation validated")

        print("\nPRACTICAL 5: FOREIGN KEY VALIDATION")

        # (child_table, parent_table, foreign_key)
        relationships = [

            (
                "purchase_order_headers",
                "suppliers",
                "supplier_id"
            ),

            (
                "purchase_order_headers",
                "departments",
                "department_id"
            ),

            (
                "purchase_order_lines",
                "purchase_order_headers",
                "po_id"
            ),

            (
                "purchase_order_lines",
                "items",
                "item_id"
            ),

            (
                "goods_reciepts",
                "purchase_order_lines",
                "po_line_id"
            ),

            (
                "invoices",
                "purchase_order_headers",
                "po_id"
            ),

            (
                "payments",
                "invoices",
                "invoice_id"
            )
        ]

        fk_results = []

        for child, parent, key in relationships:

            orphan_df = datasets[child].join(

                datasets[parent].select(key),

                on=key,

                how="left_anti"
            )

            orphan_count = orphan_df.count()

            validation_status = (
                "PASS"
                if orphan_count == 0
                else "FAIL"
            )

            fk_results.append(
                (
                    child,
                    parent,
                    key,
                    orphan_count,
                    validation_status
                )
            )

            if orphan_count > 0:

                orphan_df.show(10, truncate=False)
            
        fk_report_df = spark.createDataFrame(

            fk_results,

            [
                "child_table",
                "parent_table",
                "foreign_key",
                "orphan_count",
                "status"
            ]
        )

        fk_report_df.show(truncate=False)

        failed_relationships = [
            result

            for result in fk_results

            if result[3] > 0
        ]

        if failed_relationships:

            raise ValueError(
                f"Foreign key validation failed: "
                f"{failed_relationships}"
            )

        print("PASS: All seven foreign key relationships validated")

        invalid_po_df = (
            po_df
            .filter(F.col("po_id") == 100)
            .withColumn(
                "supplier_id",
                F.lit(-999)
            )
        )

        orphan_test_df = invalid_po_df.join(
            suppliers_df,
            on="supplier_id",
            how="left_anti"
        )

        orphan_test_df.select(
            "po_id",
            "supplier_id"
        ).show()

        assert orphan_test_df.count() == 1

        print("PASS: Invalid foreign key detected")

        print("\nPASS: Session 9.3.3 implementation validated")

    finally:

        spark.stop()


if __name__ == "__main__":

    main()