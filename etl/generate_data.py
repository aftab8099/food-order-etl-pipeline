"""
Synthetic data generator — Indian food-delivery domain (Swiggy/Zomato-style).

Generates realistic-but-FAKE data: customers, restaurants, menu items,
delivery partners and orders across 5 Indian cities for 30 days.

IMPORTANT: All data is synthetic demo data. It is NOT real Swiggy/Zomato
data and must never be presented as such.

A small, KNOWN set of dirty rows is injected into orders.csv on purpose
so the ETL pipeline's data-quality rules have something to quarantine:
  - 40 duplicate order_id rows
  - 30 rows with a missing customer_id
  - 30 rows with a negative total_amount
  - 25 rows with an invalid order_date
  - 25 rows with a missing restaurant_id
Total raw orders = 5,200 clean + 150 dirty = 5,350 rows.

Usage:
    python etl/generate_data.py            # regenerates data/raw/*.csv
    python etl/generate_data.py --seed 7   # reproducible with another seed

Output (data/raw/):
    customers.csv, restaurants.csv, menu_items.csv,
    delivery_partners.csv, orders.csv
"""

import argparse
import csv
import os
import random
from datetime import date, datetime, timedelta

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_DIR = os.path.join(BASE_DIR, "data", "raw")

# ---------------------------------------------------------------------------
# Domain constants
# ---------------------------------------------------------------------------
CITIES = {
    # city -> (state, share of orders, tier)
    "Delhi": ("Delhi", 0.28, "Tier 1"),
    "Mumbai": ("Maharashtra", 0.24, "Tier 1"),
    "Bengaluru": ("Karnataka", 0.22, "Tier 1"),
    "Hyderabad": ("Telangana", 0.16, "Tier 1"),
    "Ghaziabad": ("Uttar Pradesh", 0.10, "Tier 2"),
}

CUISINES = [
    "North Indian", "South Indian", "Chinese", "Biryani", "Pizza",
    "Burger", "Street Food", "Desserts", "Continental", "Mughlai",
]

# Menu items per cuisine: (item_name, category, price_range)
MENU = {
    "North Indian": [("Butter Chicken", "Main Course", (220, 380)),
                     ("Dal Makhani", "Main Course", (140, 220)),
                     ("Paneer Butter Masala", "Main Course", (180, 280)),
                     ("Tandoori Chicken", "Starter", (240, 380)),
                     ("Chole Bhature", "Main Course", (120, 200)),
                     ("Kadai Paneer", "Main Course", (170, 260))],
    "South Indian": [("Masala Dosa", "Main Course", (90, 160)),
                     ("Idli Sambar", "Breakfast", (60, 110)),
                     ("Medu Vada", "Breakfast", (50, 90)),
                     ("Uttapam", "Breakfast", (100, 170)),
                     ("Mysore Dosa", "Main Course", (110, 180)),
                     ("Filter Coffee", "Beverage", (30, 60))],
    "Chinese": [("Hakka Noodles", "Main Course", (130, 220)),
                ("Manchurian", "Main Course", (140, 230)),
                ("Chilli Paneer", "Starter", (160, 250)),
                ("Fried Rice", "Main Course", (120, 210)),
                ("Spring Rolls", "Starter", (90, 160)),
                ("Dim Sum", "Starter", (150, 260))],
    "Biryani": [("Chicken Biryani", "Main Course", (180, 320)),
                ("Mutton Biryani", "Main Course", (260, 420)),
                ("Veg Biryani", "Main Course", (130, 220)),
                ("Hyderabadi Biryani", "Main Course", (200, 350)),
                ("Egg Biryani", "Main Course", (120, 200))],
    "Pizza": [("Margherita Pizza", "Main Course", (180, 350)),
              ("Farmhouse Pizza", "Main Course", (240, 420)),
              ("Peppy Paneer Pizza", "Main Course", (220, 400)),
              ("Chicken Tikka Pizza", "Main Course", (260, 450)),
              ("Cheese Burst Pizza", "Main Course", (280, 480))],
    "Burger": [("Veg Burger", "Main Course", (80, 150)),
               ("Chicken Burger", "Main Course", (120, 220)),
               ("Cheese Burger", "Main Course", (110, 200)),
               ("Paneer Burger", "Main Course", (100, 180)),
               ("Double Patty Burger", "Main Course", (180, 300))],
    "Street Food": [("Pani Puri", "Snacks", (40, 90)),
                    ("Pav Bhaji", "Main Course", (90, 160)),
                    ("Vada Pav", "Snacks", (30, 70)),
                    ("Chole Kulche", "Main Course", (80, 140)),
                    ("Bhel Puri", "Snacks", (50, 100))],
    "Desserts": [("Gulab Jamun (2 pc)", "Dessert", (60, 110)),
                 ("Rasmalai", "Dessert", (80, 150)),
                 ("Chocolate Brownie", "Dessert", (90, 180)),
                 ("Ice Cream Sundae", "Dessert", (100, 200)),
                 ("Kulfi Falooda", "Dessert", (90, 160))],
    "Continental": [("Pasta Alfredo", "Main Course", (180, 320)),
                    ("Grilled Sandwich", "Snacks", (100, 190)),
                    ("Caesar Salad", "Starter", (140, 240)),
                    ("Garlic Bread", "Starter", (80, 150)),
                    ("Pancakes", "Breakfast", (120, 220))],
    "Mughlai": [("Mutton Rogan Josh", "Main Course", (260, 420)),
                ("Chicken Korma", "Main Course", (220, 360)),
                ("Nalli Nihari", "Main Course", (280, 450)),
                ("Shahi Tukda", "Dessert", (100, 180))],
}

RESTAURANT_NAMES = [
    "Spice Route Kitchen", "Tandoori Nights", "Dosa Corner", "Wok & Roll",
    "Burger Barn", "Sweet Tooth Desserts", "Mughal Feast", "Chaat Bazaar",
    "South Spice", "Noodle House", "Curry Leaf", "The Biryani Pot",
    "Punjabi Tadka", "Rolls & Bowls", "Cafe Aroma", "Grill House",
    "Veg Treat", "Annapurna Mess", "Kebab Junction", "Pizza Villa",
    "China Town Kitchen", "Idli Express", "Thali House", "Frankie Factory",
    "Momos Point", "Samosa Junction", "Lassi House", "Tiffin Centre",
    "Delhi Darbar", "Biryani House", "Sagar Ratna Foods", "Chai & Chaat",
    "The Dosa Plaza", "Royal Biryani", "Street Zaika", "Food Junction",
    "Taste of Punjab", "Madras Cafe", "Bamboo Shoots", "Crust & Cheese",
    "The Hungry Monk", "Cloud Kitchen Nine", "Zaika Express", "Ghar Ka Khana",
    "Spice Box", "The Roll Studio", "Dum Biryani Co", "Chowpatty Snacks",
    "Namaste Kitchen", "Flavours of India", "The Veg Kitchen", "Bite Box",
    "Curry & Crust", "The Tiffin Room", "Desi Tadka", "Noodle Theory",
    "Biryani Bay", "The Chaat House", "Pizza Point", "Dosa Factory",
]

FIRST_NAMES = ["Aarav", "Vivaan", "Aditya", "Arjun", "Sai", "Reyansh", "Ayaan",
               "Krishna", "Ishaan", "Rohan", "Kabir", "Ananya", "Diya", "Aadhya",
               "Myra", "Sara", "Ira", "Priya", "Anika", "Navya", "Riya", "Sneha",
               "Pooja", "Kavya", "Nisha", "Rahul", "Amit", "Vikram", "Neha",
               "Karan", "Simran", "Meera", "Rohit", "Tanvi", "Nikhil", "Shreya",
               "Varun", "Divya", "Manish", "Ritu", "Sanjay", "Anjali", "Deepak",
               "Kavita", "Suresh", "Pallavi", "Harish", "Sunita", "Gaurav"]
LAST_NAMES = ["Sharma", "Verma", "Patel", "Gupta", "Mehta", "Iyer", "Reddy",
              "Khan", "Singh", "Das", "Nair", "Joshi", "Agarwal", "Kapoor",
              "Malhotra", "Bhatt", "Rao", "Kulkarni", "Yadav", "Mishra",
              "Choudhary", "Jain", "Bansal", "Saxena", "Tiwari", "Chopra",
              "Nair", "Pillai", "Chatterjee", "Ghosh"]

PAYMENT_MODES = ["UPI", "Card", "Cash", "Wallet", "NetBanking"]
PAYMENT_WEIGHTS = [0.55, 0.20, 0.12, 0.08, 0.05]
VEHICLES = ["Bike", "Scooter", "Cycle"]

# Hour-of-day weights: lunch (12-14) and dinner (19-22) peaks.
HOUR_WEIGHTS = [1, 1, 1, 1, 1, 1, 2, 3, 5, 6, 7, 8,
                12, 13, 9, 6, 5, 6, 8, 12, 13, 11, 6, 3]

N_CUSTOMERS = 2000
N_RESTAURANTS = 60
N_PARTNERS = 120
N_CLEAN_ORDERS = 5200
START_DATE = date(2026, 11, 3)
N_DAYS = 30

# Dirty-row injection counts (must match the ETL's expected quarantine).
N_DUP = 40
N_NULL_CUSTOMER = 30
N_NEG_AMOUNT = 30
N_BAD_DATE = 25
N_NULL_RESTAURANT = 25


def _pick(rng, items, weights=None):
    return rng.choices(items, weights=weights, k=1)[0]


def _mask_phone(rng):
    # Masked phone: only the shape is realistic, digits are random.
    return f"9{''.join(rng.choices('0123456789', k=4))}XXXXX"


def generate(seed=42):
    rng = random.Random(seed)
    os.makedirs(RAW_DIR, exist_ok=True)

    # --- Customers -------------------------------------------------------
    customers = []
    for i in range(1, N_CUSTOMERS + 1):
        name = f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}"
        city = _pick(rng, list(CITIES), [v[1] for v in CITIES.values()])
        signup = START_DATE - timedelta(days=rng.randint(30, 900))
        customers.append({
            "customer_id": f"CUST{i:05d}",
            "customer_name": name,
            "city": city,
            "signup_date": signup.isoformat(),
            "phone": _mask_phone(rng),
            "is_premium": "Y" if rng.random() < 0.18 else "N",
        })

    # --- Restaurants ------------------------------------------------------
    restaurants = []
    for i in range(1, N_RESTAURANTS + 1):
        city = _pick(rng, list(CITIES), [v[1] for v in CITIES.values()])
        cuisine = rng.choice(CUISINES)
        restaurants.append({
            "restaurant_id": f"REST{i:03d}",
            "restaurant_name": f"{RESTAURANT_NAMES[i - 1]} — {city}",
            "city": city,
            "cuisine": cuisine,
            "rating": round(rng.uniform(3.4, 4.9), 1),
            "is_veg": "Y" if rng.random() < 0.25 else "N",
            "avg_prep_time_min": rng.randint(12, 35),
        })

    # --- Menu items (2-4 per restaurant) ----------------------------------
    menu_items = []
    item_no = 1
    for r in restaurants:
        dishes = rng.sample(MENU[r["cuisine"]], k=rng.randint(2, 4))
        for name, category, (lo, hi) in dishes:
            price = rng.randint(lo, hi)
            menu_items.append({
                "item_id": f"ITEM{item_no:04d}",
                "restaurant_id": r["restaurant_id"],
                "item_name": name,
                "category": category,
                "price": price,
                "is_veg": "Y" if rng.random() < 0.4 else "N",
            })
            item_no += 1

    # --- Delivery partners ------------------------------------------------
    partners = []
    for i in range(1, N_PARTNERS + 1):
        city = _pick(rng, list(CITIES), [v[1] for v in CITIES.values()])
        partners.append({
            "partner_id": f"DP{i:03d}",
            "partner_name": f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}",
            "city": city,
            "vehicle_type": rng.choice(VEHICLES),
            "rating": round(rng.uniform(3.8, 5.0), 1),
        })

    # --- Orders (clean base) ----------------------------------------------
    items_by_restaurant = {}
    for item in menu_items:
        items_by_restaurant.setdefault(item["restaurant_id"], []).append(item)
    restaurants_by_city = {}
    for r in restaurants:
        restaurants_by_city.setdefault(r["city"], []).append(r)
    partners_by_city = {}
    for p in partners:
        partners_by_city.setdefault(p["city"], []).append(p)
    customers_by_city = {}
    for c in customers:
        customers_by_city.setdefault(c["city"], []).append(c)

    orders = []
    for n in range(1, N_CLEAN_ORDERS + 1):
        city = _pick(rng, list(CITIES), [v[1] for v in CITIES.values()])
        restaurant = rng.choice(restaurants_by_city[city])
        item = rng.choice(items_by_restaurant[restaurant["restaurant_id"]])
        # Customers usually order in their own city (85%), sometimes elsewhere.
        cust_city = city if rng.random() < 0.85 else rng.choice(list(CITIES))
        customer = rng.choice(customers_by_city[cust_city])
        partner = rng.choice(partners_by_city[city])

        day = START_DATE + timedelta(days=rng.randint(0, N_DAYS - 1))
        hour = rng.choices(range(24), weights=HOUR_WEIGHTS, k=1)[0]
        ts = datetime(day.year, day.month, day.day, hour,
                      rng.randint(0, 59), rng.randint(0, 59))

        quantity = rng.choices([1, 2, 3, 4], weights=[0.55, 0.28, 0.12, 0.05])[0]
        subtotal = quantity * item["price"]
        discount = rng.choice([0, 0, 0, 20, 30, 50, 75, 100])
        discount = min(discount, subtotal - 10)  # keep amount positive
        delivery_fee = rng.choice([0, 0, 20, 30, 40])
        total = subtotal - discount + delivery_fee

        status = rng.choices(["Delivered", "Cancelled", "Refunded"],
                             weights=[0.90, 0.08, 0.02])[0]
        delivery_time = rng.randint(20, 65) if status == "Delivered" else ""

        orders.append({
            "order_id": f"ORD{n:06d}",
            "customer_id": customer["customer_id"],
            "restaurant_id": restaurant["restaurant_id"],
            "item_id": item["item_id"],
            "partner_id": partner["partner_id"],
            "order_date": day.isoformat(),
            "order_timestamp": ts.strftime("%Y-%m-%d %H:%M:%S"),
            "quantity": quantity,
            "item_price": item["price"],
            "total_amount": total,
            "discount": discount,
            "delivery_fee": delivery_fee,
            "payment_mode": _pick(rng, PAYMENT_MODES, PAYMENT_WEIGHTS),
            "order_status": status,
            "delivery_time_min": delivery_time,
            "city": city,
        })

    # --- Inject KNOWN dirty rows (for DQ quarantine testing) --------------
    dirty = []
    clean_sample = rng.sample(orders, N_DUP + N_NULL_CUSTOMER + N_NEG_AMOUNT
                              + N_BAD_DATE + N_NULL_RESTAURANT)
    idx = 0
    for _ in range(N_DUP):  # exact duplicate order_id
        row = dict(clean_sample[idx]); idx += 1
        dirty.append(row)
    for _ in range(N_NULL_CUSTOMER):
        row = dict(clean_sample[idx]); idx += 1
        row["customer_id"] = ""
        dirty.append(row)
    for _ in range(N_NEG_AMOUNT):
        row = dict(clean_sample[idx]); idx += 1
        row["total_amount"] = -abs(int(row["total_amount"]))
        dirty.append(row)
    for _ in range(N_BAD_DATE):
        row = dict(clean_sample[idx]); idx += 1
        row["order_date"] = rng.choice(["2026-13-40", "not-a-date", "32/11/2026"])
        dirty.append(row)
    for _ in range(N_NULL_RESTAURANT):
        row = dict(clean_sample[idx]); idx += 1
        row["restaurant_id"] = ""
        dirty.append(row)

    rng.shuffle(dirty)
    all_orders = orders + dirty
    rng.shuffle(all_orders)

    # --- Write CSVs ---------------------------------------------------------
    def _write(name, rows, fields):
        path = os.path.join(RAW_DIR, name)
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader()
            w.writerows(rows)
        return path

    _write("customers.csv", customers, list(customers[0]))
    _write("restaurants.csv", restaurants, list(restaurants[0]))
    _write("menu_items.csv", menu_items, list(menu_items[0]))
    _write("delivery_partners.csv", partners, list(partners[0]))
    _write("orders.csv", all_orders, list(all_orders[0]))

    counts = {
        "customers": len(customers),
        "restaurants": len(restaurants),
        "menu_items": len(menu_items),
        "delivery_partners": len(partners),
        "orders_clean": N_CLEAN_ORDERS,
        "orders_dirty_injected": len(dirty),
        "orders_total": len(all_orders),
    }
    print("Synthetic data generated (seed=%d) in %s" % (seed, RAW_DIR))
    for k, v in counts.items():
        print(f"  {k}: {v}")
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate synthetic food-order data.")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    generate(seed=args.seed)
