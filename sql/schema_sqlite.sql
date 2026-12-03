-- =====================================================================
-- Food Order ETL Pipeline — SQLite star schema (LOCAL VERIFICATION ONLY)
-- Same tables as sql/schema.sql, minus MySQL-only features:
--  * No partitioning (SQLite has no table partitioning).
--  * Foreign keys ARE enforced here (SQLite allows them), so this
--    variant also proves referential integrity end-to-end.
--  * JSON type is TEXT here (raw_row is stored as a JSON string).
-- MySQL remains the primary target — this file exists only so the
-- pipeline can be run and verified on a machine without MySQL/Docker.
-- All data is SYNTHETIC demo data (not real Swiggy/Zomato data).
-- =====================================================================

CREATE TABLE IF NOT EXISTS dim_location (
    location_key INTEGER PRIMARY KEY AUTOINCREMENT,
    city         TEXT NOT NULL UNIQUE,
    state        TEXT NOT NULL,
    tier         TEXT NOT NULL,
    created_at   TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS dim_customer (
    customer_key  INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id   TEXT NOT NULL UNIQUE,
    customer_name TEXT NOT NULL,
    city          TEXT NOT NULL,
    signup_date   TEXT,
    is_premium    TEXT DEFAULT 'N',
    created_at    TEXT DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_customer_city ON dim_customer (city);

CREATE TABLE IF NOT EXISTS dim_restaurant (
    restaurant_key    INTEGER PRIMARY KEY AUTOINCREMENT,
    restaurant_id     TEXT NOT NULL UNIQUE,
    restaurant_name   TEXT NOT NULL,
    city              TEXT NOT NULL,
    cuisine           TEXT NOT NULL,
    rating            REAL,
    is_veg            TEXT DEFAULT 'N',
    avg_prep_time_min INTEGER,
    created_at        TEXT DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_restaurant_city ON dim_restaurant (city);
CREATE INDEX IF NOT EXISTS idx_restaurant_cuisine ON dim_restaurant (cuisine);

CREATE TABLE IF NOT EXISTS dim_menu_item (
    item_key      INTEGER PRIMARY KEY AUTOINCREMENT,
    item_id       TEXT NOT NULL UNIQUE,
    restaurant_id TEXT NOT NULL,
    item_name     TEXT NOT NULL,
    category      TEXT NOT NULL,
    price         REAL NOT NULL,
    is_veg        TEXT DEFAULT 'N',
    created_at    TEXT DEFAULT (datetime('now')),
    FOREIGN KEY (restaurant_id) REFERENCES dim_restaurant (restaurant_id)
);
CREATE INDEX IF NOT EXISTS idx_item_restaurant ON dim_menu_item (restaurant_id);
CREATE INDEX IF NOT EXISTS idx_item_category ON dim_menu_item (category);

CREATE TABLE IF NOT EXISTS dim_delivery_partner (
    partner_key  INTEGER PRIMARY KEY AUTOINCREMENT,
    partner_id   TEXT NOT NULL UNIQUE,
    partner_name TEXT NOT NULL,
    city         TEXT NOT NULL,
    vehicle_type TEXT,
    rating       REAL,
    created_at   TEXT DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_partner_city ON dim_delivery_partner (city);

CREATE TABLE IF NOT EXISTS dim_date (
    date_key    INTEGER PRIMARY KEY,
    full_date   TEXT NOT NULL UNIQUE,
    year        INTEGER NOT NULL,
    month       INTEGER NOT NULL,
    month_name  TEXT NOT NULL,
    day         INTEGER NOT NULL,
    day_of_week TEXT NOT NULL,
    is_weekend  INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_date_ym ON dim_date (year, month);

CREATE TABLE IF NOT EXISTS fact_orders (
    order_key         INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id          TEXT NOT NULL UNIQUE,
    order_date_key    INTEGER NOT NULL,
    customer_key      INTEGER NOT NULL,
    restaurant_key    INTEGER NOT NULL,
    item_key          INTEGER NOT NULL,
    partner_key       INTEGER,
    location_key      INTEGER NOT NULL,
    order_timestamp   TEXT,
    quantity          INTEGER NOT NULL,
    item_price        REAL NOT NULL,
    total_amount      REAL NOT NULL,
    discount          REAL NOT NULL DEFAULT 0,
    delivery_fee      REAL NOT NULL DEFAULT 0,
    payment_mode      TEXT NOT NULL,
    order_status      TEXT NOT NULL,
    delivery_time_min INTEGER,
    order_hour        INTEGER,
    loaded_at         TEXT DEFAULT (datetime('now')),
    FOREIGN KEY (customer_key) REFERENCES dim_customer (customer_key),
    FOREIGN KEY (restaurant_key) REFERENCES dim_restaurant (restaurant_key),
    FOREIGN KEY (item_key) REFERENCES dim_menu_item (item_key),
    FOREIGN KEY (location_key) REFERENCES dim_location (location_key)
);
CREATE INDEX IF NOT EXISTS idx_fact_customer ON fact_orders (customer_key);
CREATE INDEX IF NOT EXISTS idx_fact_restaurant ON fact_orders (restaurant_key);
CREATE INDEX IF NOT EXISTS idx_fact_date ON fact_orders (order_date_key);
CREATE INDEX IF NOT EXISTS idx_fact_status ON fact_orders (order_status);
CREATE INDEX IF NOT EXISTS idx_fact_city_hour ON fact_orders (location_key, order_hour);

CREATE TABLE IF NOT EXISTS dq_quarantine (
    quarantine_id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id        TEXT NOT NULL,
    source_file   TEXT NOT NULL,
    order_id      TEXT,
    reason        TEXT NOT NULL,
    raw_row       TEXT,
    quarantined_at TEXT DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_dq_run ON dq_quarantine (run_id);
CREATE INDEX IF NOT EXISTS idx_dq_reason ON dq_quarantine (reason);

CREATE TABLE IF NOT EXISTS etl_run_log (
    run_id           TEXT PRIMARY KEY,
    started_at       TEXT NOT NULL,
    finished_at      TEXT,
    rows_read        INTEGER NOT NULL DEFAULT 0,
    rows_loaded      INTEGER NOT NULL DEFAULT 0,
    rows_rejected    INTEGER NOT NULL DEFAULT 0,
    duplicates_found INTEGER NOT NULL DEFAULT 0,
    status           TEXT NOT NULL,
    notes            TEXT
);
CREATE INDEX IF NOT EXISTS idx_run_status ON etl_run_log (status);
