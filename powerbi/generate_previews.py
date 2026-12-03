"""Generate the 3 dashboard preview charts (PNG) from the loaded database.

These are PREVIEWS of what the Power BI dashboard will show — they let
you see the story in the data before opening Power BI. Run after the ETL:
    python powerbi/generate_previews.py
Uses the SQLite database (data/food_orders.db) if present.
"""

import os
import sqlite3

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, "data", "food_orders.db")
OUT_DIR = os.path.join(BASE_DIR, "powerbi", "previews")

plt.rcParams.update({"figure.figsize": (10, 5.5), "font.size": 11})


def main():
    if not os.path.exists(DB_PATH):
        raise SystemExit("Database not found — run the ETL first "
                         "(python etl/run_sqlite.py).")
    os.makedirs(OUT_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)

    # 1. Revenue by city -------------------------------------------------
    city = pd.read_sql_query(
        "SELECT l.city, ROUND(SUM(f.total_amount), 2) AS revenue, "
        "COUNT(*) AS orders FROM fact_orders f "
        "JOIN dim_location l ON f.location_key = l.location_key "
        "WHERE f.order_status = 'Delivered' "
        "GROUP BY l.city ORDER BY revenue DESC", conn)
    ax = city.plot.bar(x="city", y="revenue", legend=False, color="#E8503A",
                       title="Revenue by City (Delivered Orders, ₹)")
    ax.set_ylabel("Revenue (₹)")
    ax.set_xlabel("")
    for bar, val in zip(ax.patches, city["revenue"]):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height(),
                f"₹{val:,.0f}", ha="center", va="bottom", fontsize=10)
    plt.tight_layout()
    plt.savefig(os.path.join(OUT_DIR, "revenue_by_city.png"), dpi=150)
    plt.close()

    # 2. Revenue by cuisine ----------------------------------------------
    cuisine = pd.read_sql_query(
        "SELECT r.cuisine, ROUND(SUM(f.total_amount), 2) AS revenue "
        "FROM fact_orders f "
        "JOIN dim_restaurant r ON f.restaurant_key = r.restaurant_key "
        "WHERE f.order_status = 'Delivered' "
        "GROUP BY r.cuisine ORDER BY revenue", conn)
    ax = cuisine.plot.barh(x="cuisine", y="revenue", legend=False,
                           color="#2E7D32",
                           title="Revenue by Cuisine (Delivered Orders, ₹)")
    ax.set_ylabel("")
    ax.set_xlabel("Revenue (₹)")
    plt.tight_layout()
    plt.savefig(os.path.join(OUT_DIR, "revenue_by_cuisine.png"), dpi=150)
    plt.close()

    # 3. Orders by hour (peak-hour curve) ---------------------------------
    hour = pd.read_sql_query(
        "SELECT order_hour, COUNT(*) AS orders FROM fact_orders "
        "GROUP BY order_hour ORDER BY order_hour", conn)
    ax = hour.plot(x="order_hour", y="orders", kind="line", marker="o",
                   legend=False, color="#1565C0",
                   title="Orders by Hour of Day (Lunch & Dinner Peaks)")
    ax.set_xlabel("Hour of day")
    ax.set_ylabel("Orders")
    ax.set_xticks(range(0, 24))
    ax.grid(alpha=0.3)
    plt.tight_layout()
    plt.savefig(os.path.join(OUT_DIR, "orders_by_hour.png"), dpi=150)
    plt.close()

    print("Previews written to", OUT_DIR)
    print(city.to_string(index=False))
    print("\nTop cuisine:", cuisine.iloc[-1]["cuisine"],
          "₹%.0f" % cuisine.iloc[-1]["revenue"])
    print("Peak hour:", int(hour.loc[hour["orders"].idxmax(), "order_hour"]),
          "with", int(hour["orders"].max()), "orders")


if __name__ == "__main__":
    main()
