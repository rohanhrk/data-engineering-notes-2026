import csv
import json
from pathlib import Path
import pyarrow as pa
import pyarrow.parquet as pq

from db_connection import get_connection

# 1. Prepare output directory
output_dir = Path(__file__).resolve().parent.parent / "data" / "format_comparison"
output_dir.mkdir(parents=True, exist_ok=True)

# 2. Extract PostgreSQL data
query = """
    SELECT
        po_id,
        supplier_id,
        department_id,
        order_date,
        total_amount,
        status
    FROM p2p.purchase_order_headers
    ORDER BY po_id
"""

with get_connection() as conn:
    with conn.cursor() as cur:
        cur.execute(query)
        rows = cur.fetchall()
        columns = [desc[0] for desc in cur.description]

records = [dict(zip(columns, row)) for row in rows]

print(f"Extracted {len(records)} records from PostgreSQL.")

# 3. Write CSV
csv_file_path = output_dir / "purchase_orders.csv"
with open(csv_file_path, mode="w", newline="", encoding="utf-8") as csvfile:
    writer = csv.DictWriter(csvfile, fieldnames=columns)
    writer.writeheader()
    writer.writerows(records)

# 4. Write JSON
json_file_path = output_dir / "purchase_orders.json"
with open(json_file_path, mode="w", encoding="utf-8") as jsonfile:
    json.dump(records, jsonfile, default=str, indent=4)

# 5. Define parquet schema
schema = pa.schema([
    ("po_id", pa.int64()),
    ("supplier_id", pa.int64()),
    ("department_id", pa.int64()),
    ("order_date", pa.date32()),
    ("total_amount", pa.decimal128(12, 2)),
    ("status", pa.string())
])

# 6. Write Parquet
parquet_file_path = output_dir / "purchase_orders.parquet"
table = pa.Table.from_pylist(records, schema=schema)
pq.write_table(table, parquet_file_path, compression="SNAPPY")

# 7. Compare file sizes
for path in [csv_file_path, json_file_path, parquet_file_path]:
    size = path.stat().st_size
    print(f"{path.name}: {size / 1024:.2f} KB")

print("Data export completed. Files are saved in:", output_dir)