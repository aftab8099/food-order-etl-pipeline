"""Load step — dimensions, fact, quarantine and run log.

Load order matters: dimensions first (so the fact's surrogate keys exist),
then the fact, then quarantine + run log.

Dimension loads are idempotent (upserts): re-running the pipeline does
not duplicate dimension rows.
"""

import pandas as pd

# City -> state lookup for dim_location (static reference data).
CITY_STATE = {
    "Delhi": ("Delhi", "Tier 1"),
    "Mumbai": ("Maharashtra", "Tier 1"),
    "Bengaluru": ("Karnataka", "Tier 1"),
    "Hyderabad": ("Telangana", "Tier 1"),
    "Ghaziabad": ("Uttar Pradesh", "Tier 2"),
}


def _upsert_sql(engine, table, cols, key_col):
    """INSERT ... ON DUPLICATE KEY UPDATE (MySQL) or INSERT OR IGNORE
    (SQLite — keeps the original surrogate key, so fact rows loaded in
    earlier runs still point at the right dimension rows)."""
    placeholders = ", ".join(["%s"] * len(cols))
    col_list = ", ".join(cols)
    if engine == "mysql":
        updates = ", ".join(f"{c} = VALUES({c})" for c in cols if c != key_col)
        return (f"INSERT INTO {table} ({col_list}) VALUES ({placeholders}) "
                f"ON DUPLICATE KEY UPDATE {updates}")
    return (f"INSERT OR IGNORE INTO {table} ({col_list}) "
            f"VALUES ({placeholders})")


def load_dimensions(db, raw_dir):
    """Load all dimensions from the raw CSVs. Returns a dict of
    natural-key -> surrogate-key maps used by the fact load."""
    import os

    def _read(name):
        return pd.read_csv(os.path.join(raw_dir, name), dtype=str,
                           keep_default_na=False)

    customers = _read("customers.csv")
    restaurants = _read("restaurants.csv")
    menu_items = _read("menu_items.csv")
    partners = _read("delivery_partners.csv")

    # dim_location (static, from the city list in the orders domain)
    loc_rows = [(city, state, tier)
                for city, (state, tier) in CITY_STATE.items()]
    db.executemany(
        _upsert_sql(db.engine, "dim_location",
                    ["city", "state", "tier"], "city"),
        loc_rows)

    # dim_customer
    db.executemany(
        _upsert_sql(db.engine, "dim_customer",
                    ["customer_id", "customer_name", "city", "signup_date",
                     "is_premium"], "customer_id"),
        [(r.customer_id, r.customer_name, r.city, r.signup_date or None,
          r.is_premium) for r in customers.itertuples(index=False)])
    # dim_restaurant
    db.executemany(
        _upsert_sql(db.engine, "dim_restaurant",
                    ["restaurant_id", "restaurant_name", "city", "cuisine",
                     "rating", "is_veg", "avg_prep_time_min"], "restaurant_id"),
        [(r.restaurant_id, r.restaurant_name, r.city, r.cuisine,
          float(r.rating), r.is_veg, int(r.avg_prep_time_min))
         for r in restaurants.itertuples(index=False)])
    # dim_menu_item
    db.executemany(
        _upsert_sql(db.engine, "dim_menu_item",
                    ["item_id", "restaurant_id", "item_name", "category",
                     "price", "is_veg"], "item_id"),
        [(r.item_id, r.restaurant_id, r.item_name, r.category,
          float(r.price), r.is_veg) for r in menu_items.itertuples(index=False)])
    # dim_delivery_partner
    db.executemany(
        _upsert_sql(db.engine, "dim_delivery_partner",
                    ["partner_id", "partner_name", "city", "vehicle_type",
                     "rating"], "partner_id"),
        [(r.partner_id, r.partner_name, r.city, r.vehicle_type,
          float(r.rating)) for r in partners.itertuples(index=False)])
    db.commit()

    # Surrogate-key maps (natural key -> surrogate key)
    def _map(table, natural, surrogate):
        rows = db.fetchall(f"SELECT {natural}, {surrogate} FROM {table}")
        return {str(k): v for k, v in rows}

    return {
        "customer": _map("dim_customer", "customer_id", "customer_key"),
        "restaurant": _map("dim_restaurant", "restaurant_id", "restaurant_key"),
        "menu_item": _map("dim_menu_item", "item_id", "item_key"),
        "partner": _map("dim_delivery_partner", "partner_id", "partner_key"),
        "location": _map("dim_location", "city", "location_key"),
    }


def load_dim_date(db, dim_date_df):
    db.executemany(
        _upsert_sql(db.engine, "dim_date",
                    ["date_key", "full_date", "year", "month", "month_name",
                     "day", "day_of_week", "is_weekend"], "date_key"),
        [(int(r.date_key), r.full_date.isoformat(), int(r.year), int(r.month),
          r.month_name, int(r.day), r.day_of_week, int(r.is_weekend))
         for r in dim_date_df.itertuples(index=False)])
    db.commit()


def load_fact(db, clean_df, key_maps):
    """Insert clean orders into fact_orders. Returns rows inserted."""
    rows = []
    for r in clean_df.itertuples(index=False):
        date_key = int(pd.to_datetime(r.order_date).strftime("%Y%m%d"))
        ts = (r.order_timestamp.to_pydatetime().strftime("%Y-%m-%d %H:%M:%S")
              if pd.notna(r.order_timestamp) else None)
        rows.append((
            str(r.order_id),
            date_key,
            key_maps["customer"][str(r.customer_id)],
            key_maps["restaurant"][str(r.restaurant_id)],
            key_maps["menu_item"][str(r.item_id)],
            key_maps["partner"].get(str(r.partner_id)),
            key_maps["location"][str(r.city)],
            ts,
            int(r.quantity),
            float(r.item_price),
            float(r.total_amount),
            float(r.discount),
            float(r.delivery_fee),
            str(r.payment_mode),
            str(r.order_status),
            (int(r.delivery_time_min)
             if pd.notna(r.delivery_time_min) else None),
            (int(r.order_hour) if pd.notna(r.order_hour) else None),
        ))
    sql = ("INSERT INTO fact_orders (order_id, order_date_key, customer_key, "
           "restaurant_key, item_key, partner_key, location_key, "
           "order_timestamp, quantity, item_price, total_amount, discount, "
           "delivery_fee, payment_mode, order_status, delivery_time_min, "
           "order_hour) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, "
           "%s, %s, %s, %s, %s, %s)")
    if db.engine == "mysql":
        # Idempotent fact load: skip an order_id that is already loaded.
        sql = sql.replace("INSERT INTO fact_orders",
                          "INSERT IGNORE INTO fact_orders")
    else:
        sql = sql.replace("INSERT INTO fact_orders",
                          "INSERT OR IGNORE INTO fact_orders")
    cur = db.executemany(sql, rows)
    db.commit()
    return cur.rowcount


def load_quarantine(db, run_id, rejected_df):
    """Write rejected rows to dq_quarantine (never into the fact table)."""
    if rejected_df.empty:
        return 0
    rows = [(run_id, "orders.csv",
             (r.order_id if pd.notna(r.order_id) else None),
             r.reason, r.raw_row)
            for r in rejected_df.itertuples(index=False)]
    db.executemany(
        "INSERT INTO dq_quarantine (run_id, source_file, order_id, reason, "
        "raw_row) VALUES (%s, %s, %s, %s, %s)", rows)
    db.commit()
    return len(rows)


def write_run_log(db, run_id, started_at, finished_at, counts, status, notes=""):
    db.execute(
        "INSERT INTO etl_run_log (run_id, started_at, finished_at, "
        "rows_read, rows_loaded, rows_rejected, duplicates_found, status, "
        "notes) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
        (run_id, started_at, finished_at, counts["rows_read"],
         counts["rows_loaded"], counts["rows_rejected"],
         counts["duplicates_found"], status, notes))
    db.commit()
