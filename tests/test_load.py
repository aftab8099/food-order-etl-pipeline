"""End-to-end load tests against a throwaway SQLite database.

Covers: dimension upserts are idempotent, fact rows reference real
dimension keys, rejected rows land in dq_quarantine and NEVER in the
fact table, and the run log records the counts.
"""

import os

import pandas as pd
import pytest

from etl import config as cfg
from etl.db import Database
from etl.load import (load_dim_date, load_dimensions, load_fact,
                      load_quarantine, write_run_log)
from etl.transform import build_dim_date, clean_orders


@pytest.fixture()
def db(tmp_path, monkeypatch):
    """A Database('sqlite') pointed at a temp file, schema applied."""
    monkeypatch.setattr(cfg.Config, "SQLITE_PATH", str(tmp_path / "test.db"))
    d = Database("sqlite")
    d.connect()
    schema_path = os.path.join(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))), "sql", "schema_sqlite.sql")
    with open(schema_path, encoding="utf-8") as f:
        d.execute_script(f.read())
    d.commit()
    yield d
    d.close()


@pytest.fixture()
def raw_dir(tmp_path):
    """Minimal raw CSVs (2 customers, 1 restaurant, 1 item, 1 partner)."""
    raw = tmp_path / "raw"
    raw.mkdir()
    pd.DataFrame([{"customer_id": "CUST00001", "customer_name": "Aarav Sharma",
                   "city": "Delhi", "signup_date": "2026-01-05",
                   "phone": "98765XXXXX", "is_premium": "N"},
                  {"customer_id": "CUST00002", "customer_name": "Diya Verma",
                   "city": "Mumbai", "signup_date": "2026-02-11",
                   "phone": "98765XXXXX", "is_premium": "Y"}]
                 ).to_csv(raw / "customers.csv", index=False)
    pd.DataFrame([{"restaurant_id": "REST001",
                   "restaurant_name": "Spice Route Kitchen — Delhi",
                   "city": "Delhi", "cuisine": "North Indian",
                   "rating": "4.5", "is_veg": "N",
                   "avg_prep_time_min": "25"}]
                 ).to_csv(raw / "restaurants.csv", index=False)
    pd.DataFrame([{"item_id": "ITEM0001", "restaurant_id": "REST001",
                   "item_name": "Butter Chicken", "category": "Main Course",
                   "price": "280", "is_veg": "N"}]
                 ).to_csv(raw / "menu_items.csv", index=False)
    pd.DataFrame([{"partner_id": "DP001", "partner_name": "Rohan Gupta",
                   "city": "Delhi", "vehicle_type": "Bike", "rating": "4.8"}]
                 ).to_csv(raw / "delivery_partners.csv", index=False)
    return str(raw)


def _orders_df():
    good = {"order_id": "ORD000001", "customer_id": "CUST00001",
            "restaurant_id": "REST001", "item_id": "ITEM0001",
            "partner_id": "DP001", "order_date": "2026-11-10",
            "order_timestamp": "2026-11-10 13:05:00", "quantity": "2",
            "item_price": "280", "total_amount": "590", "discount": "0",
            "delivery_fee": "30", "payment_mode": "UPI",
            "order_status": "Delivered", "delivery_time_min": "35",
            "city": "Delhi"}
    bad = dict(good, order_id="ORD000002", total_amount="-590")  # invalid
    dupe = dict(good)  # same order_id as `good`
    return pd.DataFrame([good, bad, dupe], dtype=str)


def test_full_load_end_to_end(db, raw_dir):
    key_maps = load_dimensions(db, raw_dir)
    assert len(key_maps["customer"]) == 2
    assert len(key_maps["restaurant"]) == 1
    assert len(key_maps["location"]) == 5  # the 5 static cities

    raw = _orders_df()
    clean, rejected = clean_orders(
        raw, set(key_maps["customer"]), set(key_maps["restaurant"]),
        set(key_maps["menu_item"]))
    assert len(clean) == 1
    assert len(rejected) == 2  # 1 invalid amount + 1 duplicate

    load_dim_date(db, build_dim_date(clean["order_date"]))
    inserted = load_fact(db, clean, key_maps)
    assert inserted == 1

    n_quarantined = load_quarantine(db, "testrun123", rejected)
    assert n_quarantined == 2

    # Fact holds ONLY the good row; rejected rows are NOT in the fact.
    fact_ids = [r[0] for r in db.fetchall("SELECT order_id FROM fact_orders")]
    assert fact_ids == ["ORD000001"]
    q_ids = [r[0] for r in
             db.fetchall("SELECT order_id FROM dq_quarantine")]
    assert sorted(q_ids) == ["ORD000001", "ORD000002"]
    reasons = [r[0] for r in db.fetchall("SELECT reason FROM dq_quarantine")]
    assert any(r.startswith("invalid_amount") for r in reasons)
    assert any(r.startswith("duplicate_order_id") for r in reasons)

    # Referential integrity: fact keys exist in their dimensions.
    bad_refs = db.fetchone(
        "SELECT COUNT(*) FROM fact_orders f "
        "LEFT JOIN dim_customer c ON f.customer_key = c.customer_key "
        "WHERE c.customer_key IS NULL")[0]
    assert bad_refs == 0


def test_dimension_load_is_idempotent(db, raw_dir):
    first = load_dimensions(db, raw_dir)
    second = load_dimensions(db, raw_dir)
    assert first == second
    n = db.fetchone("SELECT COUNT(*) FROM dim_customer")[0]
    assert n == 2  # no duplicates after a second load


def test_run_log_records_counts(db):
    write_run_log(db, "run999", "2026-12-02 10:00:00",
                  "2026-12-02 10:00:05",
                  {"rows_read": 100, "rows_loaded": 97,
                   "rows_rejected": 3, "duplicates_found": 1},
                  "SUCCESS")
    row = db.fetchone("SELECT rows_read, rows_loaded, rows_rejected, "
                      "duplicates_found, status FROM etl_run_log "
                      "WHERE run_id = 'run999'")
    assert row == (100, 97, 3, 1, "SUCCESS")
