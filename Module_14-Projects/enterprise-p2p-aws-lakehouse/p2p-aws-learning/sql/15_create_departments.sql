
-- Create the department master table

CREATE TABLE p2p.departments (
    department_id INTEGER PRIMARY KEY,
    department_code VARCHAR(20) NOT NULL UNIQUE,
    department_name VARCHAR(100) NOT NULL
);
