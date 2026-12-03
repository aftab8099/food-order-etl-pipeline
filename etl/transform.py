"""Transform + data-quality rules for the food-order pipeline.

Rules (applied in order — first failing rule wins, and the row is
quarantined, never loaded into fact_orders):
  1. missing_required_field — order_id / customer_id / restaurant_id /
     item_id / order_date is empty.
  2. invalid_date — order_date is not a real YYYY-MM-DD date.
  3. invalid_amount — quantity <= 0 or total_amount <= 0.
  4. unknown_reference — customer / restaurant / item id has no
     matching dimension row.
  5. duplicate_order_id — order_id already seen (keep the first row).

Everything else is cleaned: whitespace trimmed, city/payment standardised,
order_timestamp parsed, delivery_time_min coerced to int or None.
"""

import pandas as pd

REQUIRED_FIELDS = ["order_id", "customer_id", "restaurant_id", "item_id",
                   "order_date"]


def clean_orders(raw_df, valid_customers, valid_restaurants, valid_items):
    """Split raw orders into (clean_df, rejected_df).

    rejected_df has columns: order_id, reason, raw_row (JSON string).
    """
    df = raw_df.copy()
    rejected = []  # list of dicts

    def _reject(idx, row, reason):
        rejected.append({
            "order_id": str(row.get("order_id", "")) or None,
            "reason": reason,
            "raw_row": row.to_json() if hasattr(row, "to_json") else str(row),
        })

    seen_order_ids = set()
    keep_idx = []

    for idx, row in df.iterrows():
        # 1. Missing required fields
        missing = [f for f in REQUIRED_FIELDS
                   if pd.isna(row.get(f)) or str(row.get(f)).strip() == ""]
        if missing:
            _reject(idx, row, f"missing_required_field: {','.join(missing)}")
            continue
        # 2. Invalid date
        order_date = pd.to_datetime(row["order_date"], errors="coerce")
        if pd.isna(order_date):
            _reject(idx, row, "invalid_date")
            continue
        # 3. Invalid amounts
        try:
            quantity = int(row["quantity"])
            total = float(row["total_amount"])
        except (TypeError, ValueError):
            _reject(idx, row, "invalid_amount")
            continue
        if quantity <= 0 or total <= 0:
            _reject(idx, row, "invalid_amount")
            continue
        # 4. Unknown dimension references
        if str(row["customer_id"]) not in valid_customers:
            _reject(idx, row, "unknown_reference: customer_id")
            continue
        if str(row["restaurant_id"]) not in valid_restaurants:
            _reject(idx, row, "unknown_reference: restaurant_id")
            continue
        if str(row["item_id"]) not in valid_items:
            _reject(idx, row, "unknown_reference: item_id")
            continue
        # 5. Duplicates (keep first occurrence)
        order_id = str(row["order_id"])
        if order_id in seen_order_ids:
            _reject(idx, row, "duplicate_order_id")
            continue
        seen_order_ids.add(order_id)
        keep_idx.append(idx)

    clean = df.loc[keep_idx].copy()

    # --- Standardisation on the clean rows only -------------------------
    clean["order_date"] = pd.to_datetime(clean["order_date"]).dt.date
    clean["order_timestamp"] = pd.to_datetime(clean["order_timestamp"],
                                              errors="coerce")
    clean["city"] = clean["city"].astype(str).str.strip().str.title()
    clean["payment_mode"] = clean["payment_mode"].astype(str).str.strip().str.upper()
    clean["order_status"] = clean["order_status"].astype(str).str.strip().str.title()
    clean["quantity"] = clean["quantity"].astype(int)
    for col in ("item_price", "total_amount", "discount", "delivery_fee"):
        clean[col] = pd.to_numeric(clean[col], errors="coerce").fillna(0).round(2)
    clean["delivery_time_min"] = pd.to_numeric(
        clean["delivery_time_min"], errors="coerce")
    # Delivery time only makes sense for delivered orders.
    clean.loc[clean["order_status"] != "Delivered", "delivery_time_min"] = None
    clean["order_hour"] = clean["order_timestamp"].dt.hour

    rejected_df = pd.DataFrame(rejected,
                               columns=["order_id", "reason", "raw_row"])
    return clean.reset_index(drop=True), rejected_df


def build_dim_date(dates):
    """Build the date dimension from the distinct order dates."""
    rows = []
    for d in sorted(set(dates)):
        rows.append({
            "date_key": int(d.strftime("%Y%m%d")),
            "full_date": d,
            "year": d.year,
            "month": d.month,
            "month_name": d.strftime("%B"),
            "day": d.day,
            "day_of_week": d.strftime("%A"),
            "is_weekend": 1 if d.weekday() >= 5 else 0,
        })
    return pd.DataFrame(rows)


# --- Helpers used by the pytest suite ------------------------------------
def is_valid_order_row(row, valid_customers, valid_restaurants, valid_items,
                       seen_ids):
    """Single-row validator (same rules as clean_orders) — returns
    (ok: bool, reason: str|None). Kept separate so tests can check each
    rule in isolation."""
    for f in REQUIRED_FIELDS:
        if row.get(f) is None or str(row.get(f)).strip() == "":
            return False, "missing_required_field"
    if pd.isna(pd.to_datetime(row["order_date"], errors="coerce")):
        return False, "invalid_date"
    try:
        if int(row["quantity"]) <= 0 or float(row["total_amount"]) <= 0:
            return False, "invalid_amount"
    except (TypeError, ValueError):
        return False, "invalid_amount"
    if str(row["customer_id"]) not in valid_customers:
        return False, "unknown_reference: customer_id"
    if str(row["restaurant_id"]) not in valid_restaurants:
        return False, "unknown_reference: restaurant_id"
    if str(row["item_id"]) not in valid_items:
        return False, "unknown_reference: item_id"
    if str(row["order_id"]) in seen_ids:
        return False, "duplicate_order_id"
    return True, None
