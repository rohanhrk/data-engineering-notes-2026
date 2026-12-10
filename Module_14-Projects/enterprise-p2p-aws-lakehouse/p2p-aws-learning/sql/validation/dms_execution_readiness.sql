\set ON_ERROR_STOP on
\pset pager off

\echo '=== 1. Database and session ==='

SELECT
    current_database() AS database_name,
    current_user AS connected_user,
    current_timestamp AS checked_at;


\echo '=== 2. Logical replication settings ==='

SELECT
    name,
    setting,
    unit,
    pending_restart
FROM pg_settings
WHERE name IN (
    'wal_level',
    'rds.logical_replication',
    'max_replication_slots',
    'max_wal_senders',
    'max_slot_wal_keep_size'
)
ORDER BY name;


\echo '=== 3. Approved source tables ==='

SELECT
    table_schema,
    table_name
FROM information_schema.tables
WHERE table_schema = 'p2p'
  AND table_name IN (
      'departments',
      'suppliers',
      'items',
      'purchase_order_headers',
      'purchase_order_lines',
      'goods_reciepts',
      'invoices',
      'payments'
  )
ORDER BY table_name;


\echo '=== 4. Primary keys ==='

SELECT
    tc.table_name,
    string_agg(
        kcu.column_name,
        ', ' ORDER BY kcu.ordinal_position
    ) AS primary_key
FROM information_schema.table_constraints AS tc
JOIN information_schema.key_column_usage AS kcu
    ON tc.constraint_catalog = kcu.constraint_catalog
   AND tc.constraint_schema = kcu.constraint_schema
   AND tc.constraint_name = kcu.constraint_name
   AND tc.table_name = kcu.table_name
WHERE tc.constraint_type = 'PRIMARY KEY'
  AND tc.table_schema = 'p2p'
  AND tc.table_name IN (
      'departments',
      'suppliers',
      'items',
      'purchase_order_headers',
      'purchase_order_lines',
      'goods_reciepts',
      'invoices',
      'payments'
  )
GROUP BY tc.table_name
ORDER BY tc.table_name;


\echo '=== 5. Replica identity ==='

SELECT
    c.relname AS table_name,
    CASE c.relreplident
        WHEN 'd' THEN 'DEFAULT'
        WHEN 'f' THEN 'FULL'
        WHEN 'i' THEN 'INDEX'
        WHEN 'n' THEN 'NOTHING'
    END AS replica_identity
FROM pg_class AS c
JOIN pg_namespace AS n
    ON n.oid = c.relnamespace
WHERE n.nspname = 'p2p'
  AND c.relname IN (
      'departments',
      'suppliers',
      'items',
      'purchase_order_headers',
      'purchase_order_lines',
      'goods_reciepts',
      'invoices',
      'payments'
  )
ORDER BY c.relname;


\echo '=== 6. Source column definitions ==='

SELECT
    table_name,
    column_name,
    data_type,
    character_maximum_length,
    numeric_precision,
    numeric_scale,
    is_nullable,
    column_default
FROM information_schema.columns
WHERE table_schema = 'p2p'
  AND table_name IN (
      'departments',
      'suppliers',
      'items',
      'purchase_order_headers',
      'purchase_order_lines',
      'goods_reciepts',
      'invoices',
      'payments'
  )
ORDER BY table_name, ordinal_position;


\echo '=== 7. Potential LOB column sizes in bytes ==='

SELECT format(
    'SELECT %L AS table_name,
            %L AS column_name,
            COALESCE(
                MAX(%s),
                0
            ) AS max_bytes
     FROM %I.%I;',
    table_name,
    column_name,
    CASE
        WHEN data_type = 'bytea'
            THEN format('octet_length(%I)', column_name)
        ELSE format(
            'octet_length(%I::text)',
            column_name
        )
    END,
    table_schema,
    table_name
)
FROM information_schema.columns
WHERE table_schema = 'p2p'
  AND table_name IN (
      'departments',
      'suppliers',
      'items',
      'purchase_order_headers',
      'purchase_order_lines',
      'goods_reciepts',
      'invoices',
      'payments'
  )
  AND data_type IN (
      'text',
      'character varying',
      'character',
      'bytea',
      'json',
      'jsonb',
      'xml',
      'ARRAY',
      'USER-DEFINED'
  )
ORDER BY table_name, ordinal_position
\gexec


\echo '=== 8. Existing replication slots ==='

SELECT
    slot_name,
    plugin,
    database,
    active,
    restart_lsn,
    confirmed_flush_lsn
FROM pg_replication_slots
WHERE database = current_database()
ORDER BY slot_name;