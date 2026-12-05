# FINANCEFLOW — Business Requirements & Analytical Mapping

## 1. Business Context

Payment operations and financial crime/risk analysts need near-real-time visibility into payment throughput, channel reliability, customer spending behavior, merchant performance, and anomalous activity. Traditional batch-only spreadsheets fail to surface:
- Sudden spikes in payment method failure rates (e.g., UPI gateway degradation during peak hours).
- High-velocity or out-of-pattern transactions that require human review before escalation.
- Geographic or merchant-category risk concentration.

---

## 2. Core Analyst Questions Mapped to System Capabilities

| # | Business Question | Primary SQL Module | Backend Endpoint / View | Dashboard Page |
|---|---|---|---|---|
| 1 | How many transactions are happening right now? | `operational_analytics.sql` | `GET /api/v1/overview`, `WS /ws/transactions` | Executive Overview & Live Transactions |
| 2 | What is the total transaction value? | `transaction_analytics.sql` | `GET /api/v1/overview` | Executive Overview |
| 3 | Which payment methods have the highest failure rates? | `operational_analytics.sql` | `GET /api/v1/analytics/transactions` | Overview & Transaction Analytics |
| 4 | Which merchants generate the most transaction volume? | `merchant_analytics.sql` | `GET /api/v1/analytics/merchants` | Merchant Analytics |
| 5 | Which regions have unusual transaction activity? | `risk_analytics.sql` | `GET /api/v1/overview`, `GET /api/v1/risk/summary` | Overview & Risk Monitoring |
| 6 | Which customers demonstrate unusual spending patterns? | `customer_analytics.sql`, `risk_analytics.sql` | `GET /api/v1/analytics/customers` | Customer Analytics & Risk Monitoring |
| 7 | What percentage of transactions are successful, pending, or failed? | `operational_analytics.sql` | `GET /api/v1/overview` | Executive Overview |
| 8 | Which transactions require further investigation? | `risk_analytics.sql` | `GET /api/v1/risk/alerts`, `GET /api/v1/investigations` | Risk Monitoring & Investigation Center |
| 9 | How has transaction activity changed over time? | `transaction_analytics.sql` | `GET /api/v1/analytics/transactions` | Transaction Analytics |
| 10 | What operational insights can management derive from the data? | Python Insights Engine | `GET /api/v1/insights` | Executive Overview & Power BI |

---

## 3. Risk Scoring Policy (Simulated Analytical Model)

FinanceFlow computes an explainable **0–100 Risk Score** across five weighted indicators:

1. **Amount Anomaly (0–30 pts):** Compares `amount` against the customer's historical mean and standard deviation (z-score / multiplier threshold).
2. **Transaction Velocity (0–25 pts):** Counts transactions by the same `customer_id` within a sliding 15-minute window prior to `tx_timestamp`.
3. **Location Anomaly (0–20 pts):** Flags when `location_city` differs from the customer's established primary/recent cities, especially alongside short time gaps ("impossible travel").
4.


### Threshold Bands
- **0–29:** `LOW` — Normal activity; no alert generated.
- **30–59:** `MEDIUM` — Minor deviation; logged for trend monitoring.
- **60–79:** `HIGH` — Triggers `transaction_alerts` entry (`HIGH` severity) for analyst queue.
- **80–100:** `CRITICAL` — Triggers `transaction_alerts` entry (`CRITICAL` severity) for priority review.

> **Important Governance Rule:** An alert indicates a statistical or rule-based anomaly—**never** automated confirmation of fraud. Analysts record outcomes (`OPEN`, `UNDER_REVIEW`, `ESCALATED`, `RESOLVED`, `FALSE_POSITIVE`) in the Investigation Center.
