from db_connection import get_connection

with get_connection() as conn:
    with conn.cursor() as cur:
        
        cur.execute("SELECT current_database();")

        database_name = cur.fetchone()[0]
        print(f"Connected to database: {database_name}")

        cur.execute("""
        SELECT COUNT(*)
        FROM p2p.purchase_order_headers
        """)

        total_records = cur.fetchone()[0]
        print(f"Total records in purchase_order_headers: {total_records}")

        cur.execute("""
            SELECT supplier_id, supplier_name
            FROM p2p.suppliers
            ORDER BY supplier_id;
        """)

        suppliers = cur.fetchall()
        print("Suppliers:", suppliers)

        cur.execute("""
            SELECT item_id, item_name
            FROM p2p.items
            ORDER BY item_id;        
        """)
        items = cur.fetchall()
        print(f"Items: {items} of length {len(items)}")

        cur.execute("""
            SELECT department_id, department_name
            FROM p2p.departments
            ORDER BY department_id;
        """)
        departments = cur.fetchall()
        print(f"Departments: {departments} of length {len(departments)}")