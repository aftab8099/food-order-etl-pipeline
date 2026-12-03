-- =====================================================================
-- Food Order ETL Pipeline — MySQL 8 star schema (PRIMARY target)
-- Database: food_orders
-- All data is SYNTHETIC demo data (not real Swiggy/Zomato data).
--
-- Design notes (good interview talking points):
--  * Star schema: fact_orders + 6 dimensions (customer, restaurant,
--    menu_item, delivery_partner, location, date).
--  * Surrogate keys (INT AUTO_INCREMENT) on every dimension; the
--    business keys (customer_id, restaurant_id, ...) are UNIQUE so
--    dimension loads are idempotent upserts.
--  * fact_orders is PARTITIONED BY RANGE on order_date_key (one
--    partition per month). This is the "cost-aware partitioning" from
--    the brief: monthly queries prune to one partition.
--  * MySQL does NOT allow foreign keys on partitioned tables, so the
--    fact table has NO FK constraints — referential integrity is
--    enforced in the ETL instead (transform step 4: unknown_reference
--    rows are quarantined). This trade-off is deliberate and
--    documented, not an oversight.
--  * dq_quarantine holds every rejected row (never loaded into fact).
--  * etl_run_log is the audit/observability table: one row per run.
-- =====================================================================

CREATE DATABASE IF NOT EXISTS food_orders;
USE food_orders;

-- ------------------------- Dimensions --------------------------------
CREATE TABLE IF NOT EXISTS dim_location (
    location_key INT AUTO_INCREMENT PRIMARY KEY,
    city         VARCHAR(50)  NOT NULL UNIQUE,
    state        VARCHAR(50)  NOT NULL,
    tier         VARCHAR(10)  NOT NULL,
    created_at   TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS dim_customer (
    customer_key  INT AUTO_INCREMENT PRIMARY KEY,
    customer_id   VARCHAR(20)  NOT NULL UNIQUE,
    customer_name VARCHAR(100) NOT NULL,
    city          VARCHAR(50)  NOT NULL,
    signup_date   DATE,
    is_premium    CHAR(1) DEFAULT 'N',
    created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_customer_city (city)
);

CREATE TABLE IF NOT EXISTS dim_restaurant (
    restaurant_key    INT AUTO_INCREMENT PRIMARY KEY,
    restaurant_id     VARCHAR(20)  NOT NULL UNIQUE,
    restaurant_name   VARCHAR(150) NOT NULL,
    city              VARCHAR(50)  NOT NULL,
    cuisine           VARCHAR(50)  NOT NULL,
    rating            DECIMAL(2,1),
    is_veg            CHAR(1) DEFAULT 'N',
    avg_prep_time_min INT,
    created_at        TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_restaurant_city (city),
    INDEX idx_restaurant_cuisine (cuisine)
);

CREATE TABLE IF NOT EXISTS dim_menu_item (
    item_key      INT AUTO_INCREMENT PRIMARY KEY,
    item_id       VARCHAR(20)  NOT NULL UNIQUE,
    restaurant_id VARCHAR(20)  NOT NULL,
    item_name     VARCHAR(100) NOT NULL,
    category      VARCHAR(50)  NOT NULL,
    price         DECIMAL(10,2) NOT NULL,
    is_veg        CHAR(1) DEFAULT 'N',
    created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_item_restaurant (restaurant_id),
    INDEX idx_item_category (category)
);

CREATE TABLE IF NOT EXISTS dim_delivery_partner (
    partner_key  INT AUTO_INCREMENT PRIMARY KEY,
    partner_id   VARCHAR(20)  NOT NULL UNIQUE,
    partner_name VARCHAR(100) NOT NULL,
    city         VARCHAR(50)  NOT NULL,
    vehicle_type VARCHAR(20),
    rating       DECIMAL(2,1),
    created_at   TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_partner_city (city)
);

CREATE TABLE IF NOT EXISTS dim_date (
    date_key    INT PRIMARY KEY,
    full_date   DATE NOT NULL UNIQUE,
    year        INT NOT NULL,
    month       INT NOT NULL,
    month_name  VARCHAR(15) NOT NULL,
    day         INT NOT NULL,
    day_of_week VARCHAR(15) NOT NULL,
    is_weekend  TINYINT(1) NOT NULL DEFAULT 0,
    INDEX idx_date_ym (year, month)
);

-- ------------------------- Fact --------------------------------------
-- Partitioned by month on order_date_key (YYYYMMDD). Add a new
-- partition each month, for example:
--   ALTER TABLE fact_orders ADD PARTITION
--     (PARTITION p202701 VALUES LESS THAN (20270201));
CREATE TABLE IF NOT EXISTS fact_orders (
    order_key         INT AUTO_INCREMENT PRIMARY KEY,
    order_id          VARCHAR(30) NOT NULL UNIQUE,
    order_date_key    INT NOT NULL,
    customer_key      INT NOT NULL,
    restaurant_key    INT NOT NULL,
    item_key          INT NOT NULL,
    partner_key       INT,
    location_key      INT NOT NULL,
    order_timestamp   DATETIME,
    quantity          INT NOT NULL,
    item_price        DECIMAL(10,2) NOT NULL,
    total_amount      DECIMAL(10,2) NOT NULL,
    discount          DECIMAL(10,2) NOT NULL DEFAULT 0,
    delivery_fee      DECIMAL(10,2) NOT NULL DEFAULT 0,
    payment_mode      VARCHAR(20) NOT NULL,
    order_status      VARCHAR(20) NOT NULL,
    delivery_time_min INT,
    order_hour        INT,
    loaded_at         TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_fact_customer (customer_key),
    INDEX idx_fact_restaurant (restaurant_key),
    INDEX idx_fact_date (order_date_key),
    INDEX idx_fact_status (order_status),
    INDEX idx_fact_city_hour (location_key, order_hour)
)
PARTITION BY RANGE (order_date_key) (
    PARTITION p202611 VALUES LESS THAN (20261201),
    PARTITION p202612 VALUES LESS THAN (20270101),
    PARTITION pmax    VALUES LESS THAN (MAXVALUE)
);

-- ------------------ Data quality quarantine ---------------------------
CREATE TABLE IF NOT EXISTS dq_quarantine (
    quarantine_id INT AUTO_INCREMENT PRIMARY KEY,
    run_id        VARCHAR(32) NOT NULL,
    source_file   VARCHAR(100) NOT NULL,
    order_id      VARCHAR(30),
    reason        VARCHAR(200) NOT NULL,
    raw_row       JSON,
    quarantined_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_dq_run (run_id),
    INDEX idx_dq_reason (reason(50))
);

-- ------------------ ETL run log (observability) -----------------------
CREATE TABLE IF NOT EXISTS etl_run_log (
    run_id           VARCHAR(32) PRIMARY KEY,
    started_at       DATETIME NOT NULL,
    finished_at      DATETIME,
    rows_read        INT NOT NULL DEFAULT 0,
    rows_loaded      INT NOT NULL DEFAULT 0,
    rows_rejected    INT NOT NULL DEFAULT 0,
    duplicates_found INT NOT NULL DEFAULT 0,
    status           VARCHAR(20) NOT NULL,
    notes            VARCHAR(500),
    INDEX idx_run_status (status)
);
