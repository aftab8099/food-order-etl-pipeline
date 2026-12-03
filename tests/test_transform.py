"""Tests for the transform / cleaning rules (etl/transform.py)."""

import pandas as pd

from etl.transform import build_dim_date, clean_orders

CUSTOMERS = {"CUST00001", "CUST00002"}
RESTAURANTS = {"REST001"}
ITEMS = {"ITEM0001"}


def _base_row(**overrides):
    row = {
        "order_id": "ORD000001",
        "customer_id": "CUST00001",
        "restaurant_id": "REST001",
        "item_id": "ITEM0001",
        "partner_id": "DP001",
        "order_date": "2026-11-10",
        "order_timestamp": "2026-11-10 13:05:00",
        "quantity": "2",
        "item_price": "200",
        "total_amount": "430",
        "discount": "0",
        "delivery_fee": "30",
        "payment_mode": "upi",
        "order_status": "Delivered",
        "delivery_time_min": "35",
        "city": "delhi",
    }
    row.update(overrides)
    return row


def _clean(rows):
    df = pd.DataFrame(rows, dtype=str)
    return clean_orders(df, CUSTOMERS, RESTAURANTS, ITEMS)


def test_clean_row_loads_and_is_standardised():
    clean, rejected = _clean([_base_row()])
    assert len(clean) == 1 and rejected.empty
    row = clean.iloc[0]
    assert row["city"] == "Delhi"          # title-cased
    assert row["payment_mode"] == "UPI"    # upper-cased
    assert row["order_hour"] == 13
    assert row["total_amount"] == 430.0


def test_duplicate_order_id_keeps_first_only():
    clean, rejected = _clean([_base_row(), _base_row()])
    assert len(clean) == 1
    assert len(rejected) == 1
    assert rejected.iloc[0]["reason"].startswith("duplicate_order_id")


def test_missing_customer_id_is_quarantined():
    clean, rejected = _clean([_base_row(customer_id="")])
    assert clean.empty and len(rejected) == 1
    assert rejected.iloc[0]["reason"].startswith("missing_required_field")


def test_negative_amount_is_quarantined():
    clean, rejected = _clean([_base_row(total_amount="-430")])
    assert clean.empty
    assert rejected.iloc[0]["reason"] == "invalid_amount"


def test_zero_quantity_is_quarantined():
    clean, rejected = _clean([_base_row(quantity="0")])
    assert clean.empty
    assert rejected.iloc[0]["reason"] == "invalid_amount"


def test_invalid_date_is_quarantined():
    clean, rejected = _clean([_base_row(order_date="2026-13-40")])
    assert clean.empty
    assert rejected.iloc[0]["reason"] == "invalid_date"


def test_unknown_customer_is_quarantined():
    clean, rejected = _clean([_base_row(customer_id="CUST99999")])
    assert clean.empty
    assert rejected.iloc[0]["reason"].startswith("unknown_reference")


def test_cancelled_order_has_no_delivery_time():
    clean, _ = _clean([_base_row(order_status="Cancelled",
                                 delivery_time_min="")])
    assert len(clean) == 1
    assert pd.isna(clean.iloc[0]["delivery_time_min"])


def test_dim_date_flags_weekends():
    dates = [pd.to_datetime("2026-11-07").date(),   # Saturday
             pd.to_datetime("2026-11-09").date()]   # Monday
    dim = build_dim_date(dates)
    assert dim.iloc[0]["is_weekend"] == 1
    assert dim.iloc[0]["day_of_week"] == "Saturday"
    assert dim.iloc[1]["is_weekend"] == 0
    assert dim.iloc[0]["date_key"] == 20261107
