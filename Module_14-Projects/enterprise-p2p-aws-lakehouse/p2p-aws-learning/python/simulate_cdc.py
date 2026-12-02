import argparse

from db_connection import get_connection


TEST_SUPPLIER_ID = 9001
TEST_SUPPLIER_NAME = "CDC_TEST_SUPPLIER"

def simulate_insert(cur):

    cur.execute("""
        INSERT INTO p2p.suppliers (
            supplier_id,
            supplier_name,
            city
        )
        VALUES (%s, %s, %s)
        RETURNING supplier_id, supplier_name, city;
    """, (
        TEST_SUPPLIER_ID,
        TEST_SUPPLIER_NAME,
        "Guwahati"
    ))

    return cur.fetchone()

def simulate_update(cur):

    cur.execute("""
        UPDATE p2p.suppliers
        SET city = %s
        WHERE supplier_id = %s
            AND supplier_name = %s
            AND city = %s
        RETURNING supplier_id, supplier_name, city;
    """, (
        "Bengaluru",
        TEST_SUPPLIER_ID,
        TEST_SUPPLIER_NAME,
        "Guwahati"
    ))

    result = cur.fetchone()

    if result is None:
        raise ValueError(
            "No eligible CDC test supplier found."
        )

    return result

def simulate_delete(cur):

    cur.execute("""
        DELETE FROM p2p.suppliers
        WHERE supplier_id = %s
            AND supplier_name = %s
            AND city = %s
        RETURNING supplier_id, supplier_name, city;
    """, (
        TEST_SUPPLIER_ID,
        TEST_SUPPLIER_NAME,
        "Bengaluru"
    ))

    result = cur.fetchone()

    if result is None:
        raise ValueError(
            "No eligible CDC test supplier found."
        )

    return result


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--operation",
        required=True,
        choices=["insert", "update", "delete"]
    )

    args = parser.parse_args()

    operations = {
        "insert": simulate_insert,
        "update": simulate_update,
        "delete": simulate_delete
    }

    with get_connection() as conn:
        with conn.cursor() as cur:

            cur.execute(
                "SELECT pg_current_wal_lsn();"
            )

            wal_before = cur.fetchone()[0]

            result = operations[args.operation](cur)

    print(f"Operation: {args.operation.upper()}")
    print(f"Affected record: {result}")
    print(f"WAL position before: {wal_before}")
    print("Transaction committed successfully.")

    with get_connection() as conn:
        with conn.cursor() as cur:

            cur.execute(
                "SELECT pg_current_wal_lsn();"
            )

            wal_after = cur.fetchone()[0]

    print(f"WAL position after: {wal_after}")


if __name__ == "__main__":
    main()
