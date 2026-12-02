import argparse
import random
import time

from db_connection import get_connection

from generate_p2p_batch import (
    load_master_data,
    get_next_ids,
    generate_batch,
    insert_batch
)

def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--count",
        type=int,
        default=10000
    )

    parser.add_argument(
        "--batch-size",
        type=int,
        default=1000
    )

    parser.add_argument(
        "--seed",
        type=int,
        default=42
    )

    args = parser.parse_args()

    if args.count <= 0:
        parser.error("Count must be greater than zero.")

    if args.batch_size <= 0:
        parser.error("Batch size must be greater than zero.")

    rng = random.Random(args.seed)

    processed_orders = 0
    batch_number = 0

    total_counts = {
        "headers": 0,
        "lines": 0,
        "receipts": 0,
        "invoices": 0,
        "payments": 0
    }

    start_time = time.perf_counter()

    with get_connection() as conn:
        with conn.cursor() as cur:

            suppliers, departments, items = (
                load_master_data(cur)
            )
    
    try:

        while processed_orders < args.count:

            current_batch_size = min(
                args.batch_size,
                args.count - processed_orders
            )

            batch_start = time.perf_counter()

            with get_connection() as conn:
                with conn.cursor() as cur:

                    ids = get_next_ids(cur)

                    batch = generate_batch(
                        current_batch_size,
                        suppliers,
                        departments,
                        items,
                        ids,
                        rng
                    )

                    insert_batch(cur, batch)

            processed_orders += len(batch["headers"])
            batch_number += 1

            for table, records in batch.items():
                total_counts[table] += len(records)

            batch_elapsed = (
                time.perf_counter() - batch_start
            )

            progress = (
                processed_orders / args.count
            ) * 100

            print(
                f"Batch {batch_number} committed | "
                f"Orders: {processed_orders}/{args.count} | "
                f"Progress: {progress:.1f}% | "
                f"Time: {batch_elapsed:.2f}s"
            )

            del batch

    except Exception as error:

        print(f"Batch execution failed: {error}")

        print(
            f"Successfully committed orders: "
            f"{processed_orders}"
        )

        raise

    elapsed_time = (
        time.perf_counter() - start_time
    )

    total_records = sum(total_counts.values())

    print("\n--- Generation Summary ---")

    for table, count in total_counts.items():
        print(f"{table}: {count:,}")

    print(f"Total records: {total_records:,}")

    print(
        f"Execution time: "
        f"{elapsed_time:.2f} seconds"
    )

    print(
        f"Purchase orders per second: "
        f"{processed_orders / elapsed_time:.2f}"
    )

    print(
        f"Records per second: "
        f"{total_records / elapsed_time:.2f}"
    )

if __name__ == "__main__":
    main()


