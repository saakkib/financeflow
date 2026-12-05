-- =============================================================================
-- FINANCEFLOW — Customer Analytics Queries (PostgreSQL)
-- Covers top spenders, segment benchmarks, frequency, and behavioral shifts.
-- =============================================================================

-- -----------------------------------------------------------------------------
-- Q7. Top 10 Customers by Successful Transaction Value
-- Business Question: Which customers generate the highest settled payment
-- volume and value, and what is their primary payment method?
-- -----------------------------------------------------------------------------
WITH customer_totals AS (
    SELECT
        c.customer_id,
        c.full_name,
        c.city,
        c.customer_segment,
        COUNT(t.transaction_id)                                             AS tx_count,
        ROUND(SUM(t.amount), 2)                                             AS total_spend_inr,
        ROUND(AVG(t.amount), 2)                                             AS avg_ticket_inr,
        MAX(t.amount)                                                       AS max_ticket_inr
    FROM customers c
    JOIN transactions t ON c.customer_id = t.customer_id
    WHERE t.transaction_status = 'SUCCESS'
      AND t.transaction_type = 'DEBIT'
    GROUP BY c.customer_id, c.full_name, c.city, c.customer_segment
),
ranked AS (
    SELECT
        *,
        DENSE_RANK() OVER (ORDER BY total_spend_inr DESC)                   AS spend_rank
    FROM customer_totals
)
SELECT
    spend_rank,
    customer_id,
    full_name,
    city,
    customer_segment,
    tx_count,
    total_spend_inr,
    avg_ticket_inr,
    max_ticket_inr
FROM ranked
WHERE spend_rank <= 10
ORDER BY spend_rank, customer_id;


-- -----------------------------------------------------------------------------
-- Q8. Customer Segment Spending Benchmarks (Mean, Median, StdDev)
-- Business Question: How do average, median, and dispersion of transaction
-- amounts compare across RETAIL, AFFLUENT, HNI, and SME customer segments?
-- -----------------------------------------------------------------------------
SELECT
    c.customer_segment,
    COUNT(DISTINCT c.customer_id)                                           AS active_customers,
    COUNT(t.transaction_id)                                                 AS total_transactions,
    ROUND(SUM(t.amount), 2)                                                 AS total_value_inr,
    ROUND(AVG(t.amount), 2)                                                 AS mean_tx_inr,
    ROUND(
        PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY t.amount)::NUMERIC,
        2
    )                                                                       AS median_tx_inr,
    ROUND(STDDEV_POP(t.amount)::NUMERIC, 2)                                 AS stddev_tx_inr
FROM customers c
JOIN transactions t ON c.customer_id = t.customer_id
WHERE t.transaction_status = 'SUCCESS'
GROUP BY c.customer_segment
ORDER BY total_value_inr DESC;


-- -----------------------------------------------------------------------------
-- Q9. Customer Transaction Frequency & High-Activity Cohort Identification
-- Business Question: How are customers segmented by transaction frequency,
-- and which high-activity customers exceed 50 transactions?
-- -----------------------------------------------------------------------------
WITH customer_freq AS (
    SELECT
        c.customer_id,
        c.full_name,
        c.city,
        c.customer_segment,
        COUNT(t.transaction_id)                                             AS tx_count,
        COUNT(DISTINCT DATE_TRUNC('day', t.tx_timestamp))                   AS active_days,
        ROUND(SUM(t.amount), 2)                                             AS total_value_inr
    FROM customers c
    JOIN transactions t ON c.customer_id = t.customer_id
    GROUP BY c.customer_id, c.full_name, c.city, c.customer_segment
    HAVING COUNT(t.transaction_id) >= 50
)
SELECT
    customer_id,
    full_name,
    city,
    customer_segment,
    tx_count,
    active_days,
    ROUND(tx_count::NUMERIC / NULLIF(active_days, 0), 2)                    AS tx_per_active_day,
    total_value_inr,
    RANK() OVER (ORDER BY tx_count DESC)                                    AS activity_rank
FROM customer_freq
ORDER BY activity_rank, total_value_inr DESC
LIMIT 25;


-- -----------------------------------------------------------------------------
-- Q10. Customer Spending Shift: Last 30 Days vs. Prior 60 Days
-- Business Question: Which customers increased their average transaction
-- spend significantly in the most recent 30 days relative to prior history?
-- -----------------------------------------------------------------------------
WITH anchor AS (
    SELECT MAX(tx_timestamp) AS max_ts FROM transactions
),
windowed AS (
    SELECT
        t.customer_id,
        SUM(CASE WHEN t.tx_timestamp >= a.max_ts - INTERVAL '30 days' THEN t.amount ELSE 0 END)
                                                                            AS recent_30d_spend,
        COUNT(*) FILTER (WHERE t.tx_timestamp >= a.max_ts - INTERVAL '30 days')
                                                                            AS recent_30d_count,
        SUM(CASE WHEN t.tx_timestamp < a.max_ts - INTERVAL '30 days' THEN t.amount ELSE 0 END)
                                                                            AS prior_spend,
        COUNT(*) FILTER (WHERE t.tx_timestamp < a.max_ts - INTERVAL '30 days')
                                                                            AS prior_count
    FROM transactions t
    CROSS JOIN anchor a
    WHERE t.transaction_status = 'SUCCESS'
    GROUP BY t.customer_id
    HAVING COUNT(*) FILTER (WHERE t.tx_timestamp >= a.max_ts - INTERVAL '30 days') >= 5
       AND COUNT(*) FILTER (WHERE t.tx_timestamp < a.max_ts - INTERVAL '30 days') >= 5
)
SELECT
    w.customer_id,
    c.full_name,
    c.customer_segment,
    w.recent_30d_count,
    ROUND(w.recent_30d_spend, 2)                                            AS recent_30d_spend_inr,
    ROUND(w.recent_30d_spend / w.recent_30d_count, 2)                       AS recent_avg_ticket_inr,
    ROUND(w.prior_spend / w.prior_count, 2)                                 AS prior_avg_ticket_inr,
    ROUND(
        100.0 * ((w.recent_30d_spend / w.recent_30d_count) - (w.prior_spend / w.prior_count))
        / NULLIF(w.prior_spend / w.prior_count, 0),
        2
    )                                                                       AS avg_ticket_change_pct
FROM windowed w
JOIN customers c ON w.customer_id = c.customer_id
ORDER BY avg_ticket_change_pct DESC
LIMIT 20;


-- -----------------------------------------------------------------------------
-- Q11. Inter-Transaction Time Interval & Multi-City Footprint per Customer
-- Business Question: What is each active customer's median time gap between
-- consecutive transactions and how many distinct cities/channels do they use?
-- -----------------------------------------------------------------------------
WITH ordered_tx AS (
    SELECT
        customer_id,
        tx_timestamp,
        location_city,
        channel,
        EXTRACT(EPOCH FROM (
            tx_timestamp - LAG(tx_timestamp) OVER (
                PARTITION BY customer_id ORDER BY tx_timestamp
            )
        )) / 3600.0                                                         AS hours_since_prev_tx
    FROM transactions
)
SELECT
    customer_id,
    COUNT(*)                                                                AS tx_count,
    COUNT(DISTINCT location_city)                                           AS distinct_cities,
    COUNT(DISTINCT channel)                                                 AS distinct_channels,
    ROUND(AVG(hours_since_prev_tx)::NUMERIC, 2)                             AS avg_gap_hours,
    ROUND(MIN(hours_since_prev_tx)::NUMERIC, 4)                             AS min_gap_hours
FROM ordered_tx
GROUP BY customer_id
HAVING COUNT(*) >= 20
ORDER BY min_gap_hours ASC, distinct_cities DESC
LIMIT 25;
