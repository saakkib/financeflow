# FINANCEFLOW — Microsoft Power BI DAX Measures

Use these DAX measures on top of the `vw_powerbi_transactions` (or `Transactions` + `Customers` + `Merchants` + `TransactionRisk`) Power BI semantic model.

---

## 1. Core Transaction & Value Measures

```dax
Total Transactions =
COUNTROWS(vw_powerbi_transactions)
```

```dax
Total Transaction Value =
SUM(vw_powerbi_transactions[amount])
```

```dax
Average Transaction Amount =
AVERAGE(vw_powerbi_transactions[amount])
```

```dax
Successful Transactions =
CALCULATE(
    COUNTROWS(vw_powerbi_transactions),
    vw_powerbi_transactions[transaction_status] = "SUCCESS"
)
```

```dax
Failed Transactions =
CALCULATE(
    COUNTROWS(vw_powerbi_transactions),
    vw_powerbi_transactions[transaction_status] = "FAILED"
)
```

```dax
Pending Transactions =
CALCULATE(
    COUNTROWS(vw_powerbi_transactions),
    vw_powerbi_transactions[transaction_status] = "PENDING"
)
```

```dax
Settled Value (INR) =
CALCULATE(
    SUM(vw_powerbi_transactions[amount]),
    vw_powerbi_transactions[transaction_status] = "SUCCESS"
)
```

---

## 2. Operational & Reliability Ratios

```dax
Success Rate =
DIVIDE([Successful Transactions], [Total Transactions], 0)
```

```dax
Failed Transaction Rate =
DIVIDE([Failed Transactions], [Total Transactions], 0)
```

```dax
Pending Transaction Rate =
DIVIDE([Pending Transactions], [Total Transactions], 0)
```

```dax
Refund Count =
CALCULATE(
    COUNTROWS(vw_powerbi_transactions),
    vw_powerbi_transactions[is_refund] = TRUE()
)
```

```dax
Refund Rate =
DIVIDE([Refund Count], [Total Transactions], 0)
```

```dax
Avg Processing Time (ms) =
AVERAGE(vw_powerbi_transactions[processing_time_ms])
```

```dax
SLA Breach Count (>2000ms) =
CALCULATE(
    COUNTROWS(vw_powerbi_transactions),
    vw_powerbi_transactions[processing_time_ms] > 2000
)
```

---

## 3. Time-Intelligence & Growth Measures

*(Requires a marked `Calendar` date table related to `vw_powerbi_transactions[tx_date]`.)*

```dax
Tx Value Previous Day =
CALCULATE(
    [Total Transaction Value],
    DATEADD('Calendar'[Date], -1, DAY)
)
```

```dax
Daily Value Growth % =
DIVIDE(
    [Total Transaction Value] - [Tx Value Previous Day],
    [Tx Value Previous Day],
    0
)
```

```dax
Rolling 7D Avg Value =
AVERAGEX(
    DATESINPERIOD('Calendar'[Date], MAX('Calendar'[Date]), -7, DAY),
    [Total Transaction Value]
)
```

---

## 4. Risk & Anomaly Measures

```dax
Average Risk Score =
AVERAGE(vw_powerbi_transactions[risk_score])
```

```dax
High Risk Transactions =
CALCULATE(
    COUNTROWS(vw_powerbi_transactions),
    vw_powerbi_transactions[risk_score] >= 60
)
```

```dax
Critical Risk Transactions =
CALCULATE(
    COUNTROWS(vw_powerbi_transactions),
    vw_powerbi_transactions[risk_score] >= 80
)
```

```dax
High Risk Rate =
DIVIDE([High Risk Transactions], [Total Transactions], 0)
```

```dax
Flagged Transaction Value (INR) =
CALCULATE(
    SUM(vw_powerbi_transactions[amount]),
    vw_powerbi_transactions[risk_score] >= 60
)
```
