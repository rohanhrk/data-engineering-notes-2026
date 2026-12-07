-- 1. PostgreSQL version and database

SELECT 
    version(),
    current_database();


-- 2. Logical replication parameter

SELECT
    name,
    setting,
    unit,
    context,
    pending_restart
FROM pg_settings
WHERE name IN (
    'wal_level',
    'max_replication_slots',
    'max_wal_senders',
    'wal_sender_timeout',
    'max_slot_wal_keep_size'
)
ORDER BY name;

-- 3. Existing replication slots

SELECT
    slot_name,
    plugin,
    slot_type,
    database,
    active,
    restart_lsn,
    confirmed_flush_lsn
FROM pg_replication_slots;

-- 4. Source table primary keys

SELECT 
    table_name,
    constraint_name
FROM information_schema.table_constraints
WHERE table_schema = 'p2p'
AND constraint_type = 'PRIMARY_KEY'
ORDER BY table_name;

-- 5. Current WAL position

SELECT pg_current_wal_lsn();

-- 6. Database size

SELECT pg_size_pretty(
    pg_database_size(current_database())
) AS database_size;