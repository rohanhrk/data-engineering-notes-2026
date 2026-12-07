
from pathlib import Path
from datetime import datetime, timezone
import json

from psycopg import sql

from db_connection import get_connection


PROJECT_ROOT = Path(__file__).resolve().parents[1]

OUTPUT_DIR = PROJECT_ROOT / "data" / "join_datasets"

SOURCE_SCHEMA = "p2p"


TABLES = {
    "suppliers": "supplier_id",
    "departments": "department_id",
    "items": "item_id",
    "purchase_order_headers": "po_id",
    "purchase_order_lines": "po_line_id",
    "goods_reciepts": "receipt_id",
    "invoices": "invoice_id",
    "payments": "payment_id"
}


def export_table(cursor, table_name, primary_key):

    # Identify the source relation safely.

    relation = sql.Identifier(
        SOURCE_SCHEMA,
        table_name
    )

    # Calculate source record count.

    count_query = sql.SQL(
        "SELECT COUNT(*) FROM {}"
    ).format(relation)

    cursor.execute(count_query)

    record_count = cursor.fetchone()[0]

    # Build PostgreSQL COPY query.

    copy_query = sql.SQL("""
        COPY (
            SELECT *
            FROM {}
            ORDER BY {}
        )
        TO STDOUT
        WITH (
            FORMAT CSV,
            HEADER TRUE
        )
    """).format(
        relation,
        sql.Identifier(primary_key)
    )

    output_path = OUTPUT_DIR / f"{table_name}.csv"

    # Stream CSV data directly into the file.

    with output_path.open("wb") as output_file:

        with cursor.copy(copy_query) as copy:

            for block in copy:

                output_file.write(block)

    return {
        "table_name": table_name,
        "file_name": output_path.name,
        "record_count": record_count,
        "file_size_bytes": output_path.stat().st_size
    }


def main():

    # Prevent accidental overwriting.

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=False
    )

    manifest = {
        "source_schema": SOURCE_SCHEMA,
        "export_started_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "datasets": {}
    }

    with get_connection() as connection:

        with connection.cursor() as cursor:

            # Consistent read-only source snapshot.

            cursor.execute("""
                SET TRANSACTION
                ISOLATION LEVEL REPEATABLE READ,
                READ ONLY
            """)

            for table_name, primary_key in TABLES.items():

                result = export_table(
                    cursor,
                    table_name,
                    primary_key
                )

                manifest["datasets"][table_name] = result

                print(
                    f"{table_name}: "
                    f"{result['record_count']} records, "
                    f"{result['file_size_bytes']} bytes"
                )

    manifest["export_completed_at"] = datetime.now(
        timezone.utc
    ).isoformat()

    manifest_path = OUTPUT_DIR / "manifest.json"

    with manifest_path.open(
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            manifest,
            file,
            indent=4
        )

    print("\nPASS: All eight datasets exported")


if __name__ == "__main__":

    main()
