import csv
import json
from decimal import Decimal
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

output_dir = Path(__file__).resolve().parent.parent / "data" / "format_comparison"

csv_file_path = output_dir / "purchase_orders.csv"
json_file_path = output_dir / "purchase_orders.json"
parquet_file_path = output_dir / "purchase_orders.parquet"

# 1. Read CSV
with csv_file_path.open(mode="r", newline="", encoding="utf-8") as csvfile:
    reader = csv.DictReader(csvfile)
    csv_records = [row for row in reader]

# 2. Read JSON
with json_file_path.open(mode="r", encoding="utf-8") as jsonfile:
    json_records = json.load(jsonfile)

# 3. Read Parquet
parquet_table = pq.read_table(parquet_file_path)
parquet_records = parquet_table.to_pylist()

# 4. Normalize data types for comparison
def normalize_record(records):
    normalized = [
        (
            int(row["po_id"]),
            int(row["supplier_id"]),
            int(row["department_id"]),
            str(row["order_date"]),
            Decimal(str(row["total_amount"])),
            row["status"]
        )
        
        for row in records

    ]

    return normalized

csv_normalized = normalize_record(csv_records)
json_normalized = normalize_record(json_records)
parquet_normalized = normalize_record(parquet_records)

# 5. Compare records
if not (len(csv_normalized) == len(json_normalized) == len(parquet_normalized)):
    raise ValueError("Record counts do not match across formats.")

# 6. Validate complete records
if not (sorted(csv_normalized) == sorted(json_normalized) == sorted(parquet_normalized)):
    raise ValueError("Records do not match across formats.")

# 7. Validate primary key uniqueness

po_ids = [row[0] for row in parquet_normalized]
if len(po_ids) != len(set(po_ids)):
    raise ValueError("Primary key uniqueness constraint violated.")

# 8. Reconcile financial totals

for name, data in [("CSV", csv_normalized), ("JSON", json_normalized), ("Parquet", parquet_normalized)]:
    total_amount = sum(row[4] for row in data)
    print(f"Total amount from {name}: {total_amount}")

# 9. inspect parquet schema
print("\nParquet Schema:")
print(parquet_table.schema)

# 10. compare storage efficiency

csv_size = csv_file_path.stat().st_size
json_size = json_file_path.stat().st_size
parquet_size = parquet_file_path.stat().st_size

reduction = (
    (csv_size - parquet_size) / csv_size 
) * 100

print(f"\nCSV size: {csv_size / 1024:.2f} KB")
print(f"JSON size: {json_size / 1024:.2f} KB")
print(f"Parquet size: {parquet_size / 1024:.2f} KB")
print(f"Storage reduction (CSV to Parquet): {reduction:.2f}%")

print("\nFile format validation completed successfully. All records match and primary key uniqueness is maintained.")


