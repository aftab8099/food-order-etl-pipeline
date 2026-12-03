# Dashboard Layout Spec — Food Order ETL Pipeline (Power BI)

Three pages. All fields come from the star schema in MySQL
(`food_orders`). Measures are defined in `measures.dax`.
All data is SYNTHETIC demo data (not real Swiggy/Zomato data).

## Page 1 — Overview
**Question it answers:** How is the business doing overall?

| # | Visual | Fields | Notes |
|---|---|---|---|
| 1 | KPI card | `Total Revenue` | Format: ₹, 0 decimals |
| 2 | KPI card | `Total Orders` | |
| 3 | KPI card | `AOV` | Format: ₹, 2 decimals |
| 4 | KPI card | `Cancellation Rate` | Format: % |
| 5 | Clustered bar chart | Axis: `dim_location[city]`, Values: `Total Revenue` | Sort descending |
| 6 | Line chart | Axis: `fact_orders[order_hour]`, Values: `Total Orders` | Shows lunch (13:00) + dinner (19–21) peaks |
| 7 | Line chart | Axis: `dim_date[full_date]`, Values: `Total Revenue` | 30-day daily trend |
| 8 | Slicer | `dim_date[month_name]` | Single-select |
| 9 | Slicer | `dim_location[city]` | Multi-select |

**Expected story (verified run, 3 Nov – 2 Dec 2026):** Delhi leads revenue
(₹4.02L), peak hour is 13:00 (509 orders), AOV ₹306.38.

## Page 2 — Restaurant Performance
**Question it answers:** Which restaurants and cuisines make the money?

| # | Visual | Fields | Notes |
|---|---|---|---|
| 1 | Bar chart (Top 10) | Axis: `dim_restaurant[restaurant_name]`, Values: `Total Revenue` | Top N filter = 10 |
| 2 | Horizontal bar chart | Axis: `dim_restaurant[cuisine]`, Values: `Total Revenue` | Mughlai leads in the verified run |
| 3 | Table | `restaurant_name`, `city`, `cuisine`, `Total Orders`, `Total Revenue`, `Avg Delivery Time` | Sort by revenue desc |
| 4 | Scatter chart | X: `dim_restaurant[rating]`, Y: `Total Revenue`, Details: `restaurant_name` | Does higher rating = more revenue? |
| 5 | Slicer | `dim_restaurant[cuisine]` | Multi-select |
| 6 | Slicer | `dim_location[city]` | Multi-select |

**Expected story:** Sagar Ratna Foods (Mumbai) is the top restaurant
(₹65,075 delivered revenue); Mughlai is the top cuisine (₹2.64L).

## Page 3 — Customer & Delivery
**Question it answers:** Who orders again, how do they pay, and how fast
is delivery?

| # | Visual | Fields | Notes |
|---|---|---|---|
| 1 | KPI card | `Repeat Customer Rate` | Format: % |
| 2 | KPI card | `Avg Delivery Time` | Format: 1 decimal, "min" suffix |
| 3 | Donut chart | Legend: `fact_orders[payment_mode]`, Values: `Total Orders` | UPI ≈ 54% in the verified run |
| 4 | Bar chart | Axis: `dim_location[city]`, Values: `Avg Delivery Time` | Target line at 30 min |
| 5 | Bar chart | Axis: `dim_location[city]`, Values: `Cancellation Rate` | Overall 8.31% in the verified run |
| 6 | Table (Top 10 customers) | `dim_customer[customer_name]`, `city`, `Total Orders`, `Total Revenue` | Sort by revenue desc |
| 7 | Slicer | `fact_orders[payment_mode]` | Multi-select |

## Theme
- Use the built-in **"Innovate"** or a custom theme: accent `#E8503A`
  (food-delivery red), secondary `#1565C0`, success `#2E7D32`.
- Page size 16:9, white background, card titles in 12pt semibold.
