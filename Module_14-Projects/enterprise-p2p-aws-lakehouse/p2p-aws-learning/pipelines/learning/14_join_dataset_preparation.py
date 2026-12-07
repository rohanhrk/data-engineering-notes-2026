from pathlib import Path
import json

from pyspark.sql import SparkSession
from pyspark.sql import functions as F

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = PROJECT_ROOT / "data" / "join_datasets"

SCHEMAS = {
    "suppliers" : """
        supplier_id INT,
        supplier_name STRING,
        city STRING
    """,

    "departments": """
        departmetn_id INT,
        department_code STRING,
        department_name STRING
    """,

    "items": """
        item_id INT,
        item_code STRING,
        item_name STRING,
        item_category STRING,
        unit_of_measure STRING
    """,

    "purchase_order_headers": """
        po_id INT,
        supplier_id INT,
        order_date DATE,
        total_amount DECIMAL(12,2),
        status STRING,
        department_id INT
    """,

    "purchase_order_lines": """
        po_line_id INT,
        po_id INT,
        line_number INT,
        item_name STRING,
        quantity INT,
        unit_price DECIMAL(12,2),
        item_id INT
    """,

    "goods_reciepts": """
        receipt_id INT,
        po_line_id INT,
        receipt_date DATE,
        received_quantity INT
    """,

    "invoices": """
        invoice_id INT,
        invoice_number STRING,
        po_id INT,
        invoice_date DATE,
        invoice_amount DECIMAL(12,2),
        due_date DATE
    """,

    "payments": """
        payment_id INT,
        invoice_id INT,
        payment_date DATE,
        payment_amount DECIMAL(12,2),
        payment_method STRING
    """
}

PRIMARY_KEYS = {
    "suppliers": "supplier_id",

    "departments": "department_id",

    "items": "item_id",

    "purchase_order_headers": "po_id",

    "purchase_order_lines": "po_line_id",

    "goods_receipts": "receipt_id",

    "invoices": "invoice_id",

    "payments": "payment_id"
}

def load_dataset(spark, table_name, schema):

    file_path = DATA_DIR / f"{table_name}.csv"

    if not file_path.is_file():

        raise FileNotFoundError(file_path)

    return (
        spark.read
        .option("header", True)
        .option("enforceSchema", False)
        .option("mode", "FAILFAST")
        .option("dateFormat", "yyyy-MM-dd")
        .schema(schema)
        .csv(file_path.as_posix())
    )

def validate_dataset(df, primary_key, expected_count):

    result = df.agg(

        F.count("*").alias("record_count"),

        F.count(primary_key).alias("non_null_keys"),

        F.countDistinct(primary_key).alias("distinct_keys")

    ).first()

    record_count = result["record_count"]

    null_keys = (
        record_count - result["non_null_keys"]
    )

    duplicate_keys = (
        result["non_null_keys"] - result["distinct_keys"]
    )

    if record_count != expected_count:

        raise ValueError(
            "Source record count mismatch"
        )

    if null_keys > 0 or duplicate_keys > 0:

        raise ValueError(
            f"Invalid primary key: {primary_key}, "
            f"nulls={null_keys}, "
            f"duplicates={duplicate_keys}"
        )

    return {
        "record_count": record_count,
        "null_keys": null_keys,
        "duplicate_keys": duplicate_keys
    }

def main():

    manifest_path = DATA_DIR / "manifest.json"

    with manifest_path.open(
        "r",
        encoding="utf-8"
    ) as file:

        manifest = json.load(file)

    spark = (
        SparkSession.builder
        .appName("P2P Join Dataset Preparation")
        .master("local[2]")
        .config("spark.sql.ansi.enabled", "true")
        .config("spark.sql.shuffle.partitions", "4")
        .getOrCreate()
    )

    spark.sparkContext.setLogLevel("WARN")

    try:

        datasets = {}

        for table_name, schema in SCHEMAS.items():

            df = load_dataset(
                spark,
                table_name,
                schema
            )

            expected_count = manifest[
                "datasets"
            ][table_name]["record_count"]

            result = validate_dataset(
                df,
                PRIMARY_KEYS[table_name],
                expected_count
            )

            datasets[table_name] = df

            print(f"\nDATASET: {table_name}")

            print(result)

            df.printSchema()

            df.show(3, truncate=False)

        print("\nPASS: All eight datasets loaded")

        # Assign business-friendly DataFrame names.

        suppliers_df = datasets["suppliers"]

        departments_df = datasets["departments"]

        items_df = datasets["items"]

        po_headers_df = datasets["purchase_order_headers"]

        po_lines_df = datasets["purchase_order_lines"]

        receipts_df = datasets["goods_receipts"]

        invoices_df = datasets["invoices"]

        payments_df = datasets["payments"]

        # Add join experiments here.

        enriched_po_df = (
            po_headers_df
            .join(
                suppliers_df,
                on="supplier_id",
                how="inner"
            )
            .select(
                "po_id",
                "supplier_id",
                "supplier_name",
                "total_amount",
                "status"
            )
        )

        enriched_po_df.show(
            10,
            truncate=False
        )

        source_result = po_headers_df.agg(

            F.count("*").alias("orders"),

            F.sum("total_amount").alias("amount")

        ).first()

        joined_result = enriched_po_df.agg(

            F.count("*").alias("orders"),

            F.sum("total_amount").alias("amount")

        ).first()


        print("SOURCE:", source_result)
        print("JOINED:", joined_result)

        assert source_result["orders"] == (
            joined_result["orders"]
        )

        assert source_result["amount"] == (
            joined_result["amount"]
        )

        print("PASS: Supplier enrichment reconciled")

    finally:

        spark.stop()


if __name__ == "__main__":

    main()
