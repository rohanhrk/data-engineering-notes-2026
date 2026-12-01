CREATE TABLE p2p.items (
    item_id INTEGER PRIMARY KEY,
    item_code VARCHAR(20) NOT NULL UNIQUE,
    item_name VARCHAR(100) NOT NULL,
    item_category VARCHAR(50) NOT NULL,
    unit_of_measure VARCHAR(10) NOT NULL
        CHECK (unit_of_measure IN ('EA', 'KG', 'L', 'M', 'BOX'))
);