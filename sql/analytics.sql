-- =====================================================================
-- Food Order ETL Pipeline — Business analytics (MySQL dialect)
-- Run against the food_orders database after the ETL load.
--   mysql -u etl_user -p food_orders < sql/analytics.sql
-- All data is SYNTHETIC demo data (not real Swiggy/Zomato data).
-- =====================================================================

-- Q1. Revenue by city (with share of total revenue) ---------------------
SELECT l.city,
       COUNT(*) AS total_orders,
       ROUND(SUM(f.total_amount), 2) AS revenue,
       ROUND(SUM(f.total_amount) * 100 /
             SUM(SUM(f.total_amount)) OVER (), 2) AS revenue_share_pct,
       ROUND(AVG(f.total_amount), 2) AS avg_order_value
FROM fact_orders f
JOIN dim_location l ON f.location_key = l.location_key
WHERE f.order_status = 'Delivered'
GROUP BY l.city
ORDER BY revenue DESC;

-- Q2. Revenue by cuisine --------------------------------------------------
SELECT r.cuisine,
       COUNT(*) AS total_orders,
       ROUND(SUM(f.total_amount), 2) AS revenue,
       ROUND(AVG(f.total_amount), 2) AS avg_order_value
FROM fact_orders f
JOIN dim_restaurant r ON f.restaurant_key = r.restaurant_key
WHERE f.order_status = 'Delivered'
GROUP BY r.cuisine
ORDER BY revenue DESC;

-- Q3. Top 10 restaurants by revenue ---------------------------------------
SELECT r.restaurant_name,
       r.city,
       r.cuisine,
       COUNT(*) AS total_orders,
       ROUND(SUM(f.total_amount), 2) AS revenue,
       ROUND(AVG(f.delivery_time_min), 1) AS avg_delivery_min
FROM fact_orders f
JOIN dim_restaurant r ON f.restaurant_key = r.restaurant_key
WHERE f.order_status = 'Delivered'
GROUP BY r.restaurant_name, r.city, r.cuisine
ORDER BY revenue DESC
LIMIT 10;

-- Q4. Average order value (AOV) — overall and by city ----------------------
SELECT 'Overall' AS city,
       COUNT(*) AS total_orders,
       ROUND(AVG(total_amount), 2) AS avg_order_value,
       ROUND(MIN(total_amount), 2) AS min_order,
       ROUND(MAX(total_amount), 2) AS max_order
FROM fact_orders
WHERE order_status = 'Delivered'
UNION ALL
SELECT l.city,
       COUNT(*),
       ROUND(AVG(f.total_amount), 2),
       ROUND(MIN(f.total_amount), 2),
       ROUND(MAX(f.total_amount), 2)
FROM fact_orders f
JOIN dim_location l ON f.location_key = l.location_key
WHERE f.order_status = 'Delivered'
GROUP BY l.city
ORDER BY avg_order_value DESC;

-- Q5. Peak ordering hour (when do people order most?) ----------------------
SELECT order_hour,
       COUNT(*) AS total_orders,
       ROUND(SUM(total_amount), 2) AS revenue
FROM fact_orders
GROUP BY order_hour
ORDER BY total_orders DESC;

-- Q6. Average delivery time by city -----------------------------------------
SELECT l.city,
       COUNT(*) AS delivered_orders,
       ROUND(AVG(f.delivery_time_min), 1) AS avg_delivery_min,
       ROUND(MAX(f.delivery_time_min), 1) AS max_delivery_min,
       ROUND(SUM(CASE WHEN f.delivery_time_min <= 30 THEN 1 ELSE 0 END)
             * 100 / COUNT(*), 1) AS pct_under_30_min
FROM fact_orders f
JOIN dim_location l ON f.location_key = l.location_key
WHERE f.order_status = 'Delivered'
  AND f.delivery_time_min IS NOT NULL
GROUP BY l.city
ORDER BY avg_delivery_min;

-- Q7. Payment mode mix -------------------------------------------------------
SELECT payment_mode,
       COUNT(*) AS total_orders,
       ROUND(COUNT(*) * 100 / SUM(COUNT(*)) OVER (), 1) AS share_pct,
       ROUND(SUM(total_amount), 2) AS revenue
FROM fact_orders
GROUP BY payment_mode
ORDER BY total_orders DESC;

-- Q8. Repeat customers (ordered more than once) ------------------------------
SELECT COUNT(*) AS repeat_customers,
       ROUND(COUNT(*) * 100 /
             (SELECT COUNT(DISTINCT customer_key) FROM fact_orders), 1)
             AS repeat_customer_pct
FROM (SELECT customer_key
      FROM fact_orders
      GROUP BY customer_key
      HAVING COUNT(*) > 1) AS repeaters;

-- Q8b. Top 10 customers by lifetime spend --------------------------------------
SELECT c.customer_name,
       c.city,
       COUNT(*) AS total_orders,
       ROUND(SUM(f.total_amount), 2) AS lifetime_value
FROM fact_orders f
JOIN dim_customer c ON f.customer_key = c.customer_key
WHERE f.order_status = 'Delivered'
GROUP BY c.customer_name, c.city
ORDER BY lifetime_value DESC
LIMIT 10;

-- Q9. Cancellation rate by city ------------------------------------------------
SELECT l.city,
       COUNT(*) AS total_orders,
       SUM(CASE WHEN f.order_status = 'Cancelled' THEN 1 ELSE 0 END)
           AS cancelled_orders,
       ROUND(SUM(CASE WHEN f.order_status = 'Cancelled' THEN 1 ELSE 0 END)
             * 100 / COUNT(*), 2) AS cancellation_rate_pct,
       ROUND(SUM(CASE WHEN f.order_status = 'Refunded' THEN 1 ELSE 0 END)
             * 100 / COUNT(*), 2) AS refund_rate_pct
FROM fact_orders f
JOIN dim_location l ON f.location_key = l.location_key
GROUP BY l.city
ORDER BY cancellation_rate_pct DESC;

-- Q10. Daily revenue trend -------------------------------------------------------
SELECT d.full_date,
       d.day_of_week,
       COUNT(*) AS total_orders,
       ROUND(SUM(f.total_amount), 2) AS revenue
FROM fact_orders f
JOIN dim_date d ON f.order_date_key = d.date_key
WHERE f.order_status = 'Delivered'
GROUP BY d.full_date, d.day_of_week
ORDER BY d.full_date;
