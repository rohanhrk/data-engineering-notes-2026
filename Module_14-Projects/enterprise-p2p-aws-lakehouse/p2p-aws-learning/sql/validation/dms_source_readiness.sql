
-- Session 7.6.1
-- AWS DMS PostgreSQL source readiness validation
-- Read-only: does not modify database objects or data.

-- 1. Verify database connection
SELECT
    current_database() AS database_name,
    current_user AS connected_user,
    version() AS postgres_version;


-- 2. Verify logical replication parameters
SELECT
    name,
    setting,
    unit,
    pending_restart
FROM pg_settings
WHERE name IN (
    'rds.logical_replication',
    'wal_level',
    'max_replication_slots',
    'max_wal_senders',
    'wal_sender_timeout',
    'max_slot_wal_keep_size'
)
ORDER BY name;


-- 3. Inspect existing replication slots
SELECT
    slot_name,
    plugin,
    slot_type,
    database,
    active,
    restart_lsn,
    confirmed_flush_lsn
FROM pg_replication_slots;


-- 4. Inspect physical source tables
SELECT
    schemaname,
    tablename
FROM pg_tables
WHERE schemaname = 'p2p'
ORDER BY tablename;


-- 5. Validate primary keys and replica identity
SELECT
    n.nspname AS schema_name,
    c.relname AS table_name,
    EXISTS (
        SELECT 1
        FROM pg_index i
        WHERE i.indrelid = c.oid
          AND i.indisprimary
    ) AS has_primary_key,
    CASE c.relreplident
        WHEN 'd' THEN 'DEFAULT'
        WHEN 'f' THEN 'FULL'
        WHEN 'i' THEN 'INDEX'
        WHEN 'n' THEN 'NOTHING'
    END AS replica_identity
FROM pg_class c
JOIN pg_namespace n
    ON c.relnamespace = n.oid
WHERE n.nspname = 'p2p'
  AND c.relkind = 'r'
ORDER BY c.relname;


-- 6. Check installed logical replication extensions
SELECT
    extname,
    extversion
FROM pg_extension
WHERE extname = 'pglogical';


-- 7. Identify existing DMS database users
SELECT
    rolname,
    rolcanlogin,
    rolsuper,
    rolcreatedb,
    rolcreaterole
FROM pg_roles
WHERE rolname ILIKE '%dms%'
ORDER BY rolname;
