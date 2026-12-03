# Power BI Dashboard — Food Order ETL Pipeline

Build this dashboard on top of the MySQL star schema (`food_orders`).
No `.pbix` file is included — a `.pbix` is a binary file that cannot be
generated reliably by a script, so this folder gives you everything to
build it yourself in ~30 minutes, plus PNG previews of the three key
charts (see `previews/`).

> All data is SYNTHETIC demo data (not real Swiggy/Zomato data).

## 1. Connect Power BI to MySQL

1. In Power BI Desktop: **Get Data → MySQL database**.
2. Server: `localhost`, Database: `food_orders`.
3. Sign in with the MySQL user from your `.env`
   (default `etl_user` — created by `docker-compose.yml`).
4. Select **all 7 tables** and load with **Import** mode:
   `fact_orders`, `dim_customer`, `dim_restaurant`, `dim_menu_item`,
   `dim_delivery_partner`, `dim_location`, `dim_date`.
   (DirectQuery also works, but Import is faster for this size.)
5. If the MySQL connector is missing: install the
   [MySQL Connector/NET](https://dev.mysql.com/downloads/connector/net/)
   and restart Power BI Desktop.

## 2. Model — relationships (star schema)

Create these relationships in **Model view** (all single-direction,
fact → dimension, many-to-one):

```
dim_customer ────────┐
dim_restaurant ──────┤
dim_menu_item ───────┼──► fact_orders
dim_delivery_partner ┤
dim_location ────────┤
dim_date ────────────┘   (fact_orders[order_date_key] → dim_date[date_key])
```

| From (fact) | To (dimension) | Cardinality |
|---|---|---|
| `customer_key` | `dim_customer[customer_key]` | Many to one |
| `restaurant_key` | `dim_restaurant[restaurant_key]` | Many to one |
| `item_key` | `dim_menu_item[item_key]` | Many to one |
| `partner_key` | `dim_delivery_partner[partner_key]` | Many to one |
| `location_key` | `dim_location[location_key]` | Many to one |
| `order_date_key` | `dim_date[date_key]` | Many to one |

Mark `dim_date[full_date]` as the **date table** (Table tools → Mark as
date table) so time-intelligence works.

## 3. Measures

Paste the measures from `measures.dax` into the `fact_orders` table
(Modeling → New measure). At minimum: `Total Revenue`, `Total Orders`,
`AOV`, `Avg Delivery Time`, `Cancellation Rate`.

## 4. Build the three pages

See `dashboard-spec.md` for the exact page-by-page layout (visuals,
fields, filters). Quick summary:

| Page | Purpose | Key visuals |
|---|---|---|
| 1. Overview | Headline KPIs + trends | KPI cards, revenue by city, orders by hour, daily trend |
| 2. Restaurant Performance | Which restaurants/cuisines win | Top 10 restaurants, revenue by cuisine, rating vs revenue |
| 3. Customer & Delivery | Loyalty + operations | Payment mix donut, repeat-customer rate, delivery time by city, cancellation rate |

## 5. Refresh

After re-running the ETL, click **Refresh** in Power BI Desktop
(Home → Refresh). For scheduled refresh, publish to the Power BI
service and install an on-premises data gateway pointing at MySQL.

## 6. Previews

`previews/` holds three matplotlib charts generated from the loaded
database so you can see the dashboard's story before building it:
`revenue_by_city.png`, `revenue_by_cuisine.png`, `orders_by_hour.png`.
Regenerate after any ETL re-run with:

```bash
python powerbi/generate_previews.py
```
