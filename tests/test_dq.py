"""Tests for the single-row DQ validator (etl/transform.py).

Each rule is checked in isolation so a future rule change fails loudly.
"""

from etl.transform import is_valid_order_row

CUSTOMERS = {"CUST00001"}
RESTAURANTS = {"REST001"}
ITEMS = {"ITEM0001"}


def _row(**overrides):
    row = {"order_id": "ORD000001", "customer_id": "CUST00001",
           "restaurant_id": "REST001", "item_id": "ITEM0001",
           "order_date": "2026-11-10", "quantity": "1",
           "total_amount": "250"}
    row.update(overrides)
    return row


def test_valid_row_passes():
    ok, reason = is_valid_order_row(_row(), CUSTOMERS, RESTAURANTS, ITEMS, set())
    assert ok and reason is None


def test_missing_field_fails():
    ok, reason = is_valid_order_row(_row(customer_id=""), CUSTOMERS,
                                    RESTAURANTS, ITEMS, set())
    assert not ok and reason == "missing_required_field"


def test_bad_date_fails():
    ok, reason = is_valid_order_row(_row(order_date="not-a-date"), CUSTOMERS,
                                    RESTAURANTS, ITEMS, set())
    assert not ok and reason == "invalid_date"


def test_negative_amount_fails():
    ok, reason = is_valid_order_row(_row(total_amount="-5"), CUSTOMERS,
                                    RESTAURANTS, ITEMS, set())
    assert not ok and reason == "invalid_amount"


def test_unknown_restaurant_fails():
    ok, reason = is_valid_order_row(_row(restaurant_id="REST999"), CUSTOMERS,
                                    RESTAURANTS, ITEMS, set())
    assert not ok and "unknown_reference" in reason


def test_duplicate_fails():
    ok, reason = is_valid_order_row(_row(), CUSTOMERS, RESTAURANTS, ITEMS,
                                    {"ORD000001"})
    assert not ok and reason == "duplicate_order_id"
