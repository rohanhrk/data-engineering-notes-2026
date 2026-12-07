import json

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
        .appName("P2P Ranking Functions")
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

        # Add remaining practical blocks here.

        print("\nPRACTICAL 2: ROW NUMBER")

        supplier_window = (
            Window.partitionBy("supplier_id")
            .orderBy(
                F.col("total_amount").desc(),
                F.col("po_id").asc()
            )
        )

        row_number_df = po_df.withColumn(
            "row_num",
            F.row_number().over(supplier_window)
        )

        row_number_df.select(
            "po_id",
            "supplier_id",
            "total_amount",
            "row_num"
        ).orderBy(
            "supplier_id",
            "row_num"
        ).show(15)

        top_three_df = row_number_df.filter(
            F.col("row_num") <= 3
        )

        top_three_df.select(

            "supplier_id",
            "po_id",
            "total_amount",
            "row_num"

        ).orderBy(
            "supplier_id",
            "row_num"
        ).show(truncate=False)

        assert row_number_df.count() == po_df.count()

        assert top_three_df.count() == 9

        invalid_groups = (

            top_three_df

            .groupBy("supplier_id")

            .count()

            .filter(F.col("count") != 3)

            .count()
        )

        assert invalid_groups == 0

        print("PASS: Top three orders per supplier validated")

        print("\nPRACTICAL 3: RANKING COMPARISON")

        amount_window = (

            Window.partitionBy("supplier_id")

            .orderBy(
                F.col("total_amount").desc()
            )
        )

        ranking_df = (

            po_df

            .withColumn(
                "row_num",
                F.row_number().over(supplier_window)
            )

            .withColumn(
                "amount_rank",
                F.rank().over(amount_window)
            )

            .withColumn(
                "dense_amount_rank",
                F.dense_rank().over(amount_window)
            )
        )

        ranking_df.select(

            "supplier_id",
            "po_id",
            "total_amount",
            "row_num",
            "amount_rank",
            "dense_amount_rank"

        ).orderBy(
            "supplier_id",
            "row_num"
        ).show(30)

        top_row_number_df = ranking_df.filter(
            F.col("row_num") <= 3
        )

        top_rank_df = ranking_df.filter(
            F.col("amount_rank") <= 3
        )

        top_dense_rank_df = ranking_df.filter(
            F.col("dense_amount_rank") <= 3
        )

        print(
            "ROW_NUMBER top three:",
            top_row_number_df.count()
        )

        print(
            "RANK top three:",
            top_rank_df.count()
        )

        print(
            "DENSE_RANK top three:",
            top_dense_rank_df.count()
        )

        assert top_row_number_df.count() == 9

        assert (
            top_rank_df.count()
            >= top_row_number_df.count()
        )

        assert (
            top_dense_rank_df.count()
            >= top_rank_df.count()
        )

        print("PASS: Ranking selection validated")

        print("\nPRACTICAL 4: RANKING TIE TEST")

        test_df = spark.createDataFrame(

            [
                (101, 1, 100000),
                (102, 1, 80000),
                (103, 1, 80000),
                (104, 1, 60000),
                (105, 1, 40000)
            ],

            [
                "po_id",
                "supplier_id",
                "total_amount"
            ]
        )

        test_ranking_df = (

            test_df

            .withColumn(
                "row_num",
                F.row_number().over(supplier_window)
            )

            .withColumn(
                "amount_rank",
                F.rank().over(amount_window)
            )

            .withColumn(
                "dense_amount_rank",
                F.dense_rank().over(amount_window)
            )
        )

        test_ranking_df.orderBy("row_num").show()

        print("\nPRACTICAL 5: DEPARTMENT RANKING")

        department_window = (

            Window.partitionBy("department_id")

            .orderBy(
                F.col("total_amount").desc()
            )
        )

        department_ranking_df = po_df.withColumn(

            "department_rank",

            F.dense_rank().over(department_window)
        )

        highest_value_orders_df = (
            department_ranking_df.filter(
                F.col("department_rank") == 1
            )
        )

        highest_value_orders_df.select(

            "department_id",
            "po_id",
            "total_amount",
            "department_rank"

        ).orderBy(
            "department_id",
            "po_id"
        ).show(truncate=False)

        print("\nPRACTICAL 6: LATEST RECORD SELECTION")

        latest_window = (
            Window.partitionBy("supplier_id")
            .orderBy(
                F.col("order_date").desc(),
                F.col("po_id").desc()
            )
        )

        latest_orders_df = (
            po_df
            .withColumn(
                "row_num",
                F.row_number().over(latest_window)
            )
            .filter(
                F.col("row_num") == 1
            )
            .drop("row_num")
        )

        latest_orders_df.select(
            "supplier_id",
            "po_id",
            "order_date",
            "total_amount"
        ).show(truncate=False)

        assert latest_orders_df.count() == 3

        assert (

            latest_orders_df

            .select("supplier_id")

            .distinct()

            .count()

        ) == 3


        latest_date_df = po_df.groupBy(

            "supplier_id"

        ).agg(

            F.max("order_date")
            .alias("expected_latest_date")
        )

        invalid_latest_count = (

            latest_orders_df

            .join(
                latest_date_df,
                on="supplier_id",
                how="left"
            )

            .filter(

                ~F.col("order_date").eqNullSafe(
                    F.col("expected_latest_date")
                )
            )

            .count()
        )

        assert invalid_latest_count == 0

        print("PASS: Latest purchase orders validated")
    finally:

        spark.stop()
        


if __name__ == "__main__":

    main()