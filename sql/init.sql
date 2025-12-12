-- =============================================================================
-- Demo Database Initialization
-- This creates the upstream tables and downstream views for the Data Contract Agent demo
-- =============================================================================

-- =============================================================================
-- CONFIGURATION TABLE: Define which tables to monitor
-- You can customize this to monitor any table, not just 'upstream_*' prefixed ones
-- =============================================================================
CREATE TABLE IF NOT EXISTS monitored_tables (
    id SERIAL PRIMARY KEY,
    table_name VARCHAR(255) NOT NULL UNIQUE,
    table_type VARCHAR(50) NOT NULL DEFAULT 'upstream',  -- 'upstream' or 'downstream'
    description TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- =============================================================================
-- DEMO TABLES: These are example tables for demonstration
-- Replace these with your actual tables
-- =============================================================================

-- Upstream Table: orders (source of truth)
CREATE TABLE IF NOT EXISTS upstream_orders (
    id SERIAL PRIMARY KEY,
    email VARCHAR(255) NOT NULL,
    amount DECIMAL(10, 2) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Upstream Table: customers
CREATE TABLE IF NOT EXISTS upstream_customers (
    id SERIAL PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    email VARCHAR(255) NOT NULL,
    tier VARCHAR(50) DEFAULT 'standard'
);

-- Downstream View: orders_view (depends on upstream_orders)
CREATE OR REPLACE VIEW downstream_orders_view AS
SELECT 
    id,
    email,
    amount,
    created_at
FROM upstream_orders;

-- Downstream View: customer_orders_view (depends on both tables)
CREATE OR REPLACE VIEW downstream_customer_orders_view AS
SELECT 
    o.id AS order_id,
    c.name AS customer_name,
    c.email AS customer_email,
    o.amount,
    o.created_at
FROM upstream_orders o
JOIN upstream_customers c ON o.email = c.email;

-- Insert some demo data
INSERT INTO upstream_customers (name, email, tier) VALUES
    ('Alice Wang', 'alice@example.com', 'premium'),
    ('Bob Smith', 'bob@example.com', 'standard'),
    ('Carol Chen', 'carol@example.com', 'premium');

INSERT INTO upstream_orders (email, amount) VALUES
    ('alice@example.com', 199.99),
    ('bob@example.com', 49.99),
    ('alice@example.com', 299.99),
    ('carol@example.com', 149.99);

-- =============================================================================
-- SCHEMA HISTORY: Stores schema snapshots for change detection
-- =============================================================================
CREATE TABLE IF NOT EXISTS schema_history (
    id SERIAL PRIMARY KEY,
    table_name VARCHAR(255) NOT NULL,
    column_info JSONB NOT NULL,
    captured_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- =============================================================================
-- REGISTER MONITORED TABLES
-- Add your tables here to be monitored by the Agent
-- =============================================================================
INSERT INTO monitored_tables (table_name, table_type, description) VALUES
    ('upstream_orders', 'upstream', 'Orders table from source system'),
    ('upstream_customers', 'upstream', 'Customer master data'),
    ('downstream_orders_view', 'downstream', 'Orders view for analytics'),
    ('downstream_customer_orders_view', 'downstream', 'Customer orders join view')
ON CONFLICT (table_name) DO NOTHING;

-- =============================================================================
-- CAPTURE INITIAL SCHEMA SNAPSHOT
-- This captures schema for all registered upstream tables
-- =============================================================================
INSERT INTO schema_history (table_name, column_info)
SELECT 
    c.table_name,
    jsonb_agg(
        jsonb_build_object(
            'column_name', c.column_name,
            'data_type', c.data_type,
            'is_nullable', c.is_nullable
        ) ORDER BY c.ordinal_position
    )
FROM information_schema.columns c
INNER JOIN monitored_tables m ON c.table_name = m.table_name
WHERE c.table_schema = 'public' 
    AND m.table_type = 'upstream'
GROUP BY c.table_name;

