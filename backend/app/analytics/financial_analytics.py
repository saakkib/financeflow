"""
Python Financial Analytics Module (Pandas + NumPy).

Provides reusable, tested analytical functions for cleaning transaction records,
computing customer spending statistics, merchant performance, payment success rates,
period growth, and statistical anomaly detection.
"""

from __future__ import annotations

from typing import Optional

import numpy as np
import pandas as pd


def clean_and_prepare_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """
    Standardize types and remove exact duplicate transaction_ids while preserving
    audit-friendly numeric precision and UTC timestamps.
    """
    if df.empty:
        return df.copy()

    cleaned = df.copy()
    cleaned["tx_timestamp"] = pd.to_datetime(cleaned["tx_timestamp"], utc=True, errors="coerce")
    cleaned["amount"] = pd.to_numeric(cleaned["amount"], errors="coerce")
    cleaned["processing_time_ms"] = pd.to_numeric(cleaned["processing_time_ms"], errors="coerce")

    cleaned = cleaned.dropna(subset=["transaction_id", "customer_id", "tx_timestamp", "amount"])
    cleaned = cleaned[cleaned["amount"] > 0]
    cleaned = cleaned.drop_duplicates(subset=["transaction_id"], keep="first")

    if "is_refund" not in cleaned.columns:
        cleaned["is_refund"] = False
    else:
        cleaned["is_refund"] = cleaned["is_refund"].fillna(False).astype(bool)

    return cleaned.reset_index(drop=True)


def compute_customer_spending_stats(tx_df: pd.DataFrame) -> pd.DataFrame:
    """
    Calculate per-customer spending metrics using successful debit transactions:
    tx_count, total_spend, mean_spend, median_spend, std_spend, p95_spend,
    active_days, and distinct_cities.
    """
    df = clean_and_prepare_dataframe(tx_df)
    if df.empty:
        return pd.DataFrame(
            columns=[
                "customer_id", "tx_count", "total_spend", "mean_spend",
                "median_spend", "std_spend", "p95_spend", "active_days", "distinct_cities",
            ]
        )

    settled = df[(df["transaction_status"] == "SUCCESS") & (df["transaction_type"] == "DEBIT")]
    if settled.empty:
        return pd.DataFrame()

    settled = settled.assign(tx_day=settled["tx_timestamp"].dt.date)
    grouped = settled.groupby("customer_id", as_index=False).agg(
        tx_count=("transaction_id", "count"),
        total_spend=("amount", "sum"),
        mean_spend=("amount", "mean"),
        median_spend=("amount", "median"),
        std_spend=("amount", lambda s: float(np.std(s, ddof=0))),
        p95_spend=("amount", lambda s: float(np.percentile(s, 95))),
        active_days=("tx_day", "nunique"),
        distinct_cities=("location_city", "nunique"),
    )

    for col in ("total_spend", "mean_spend", "median_spend", "std_spend", "p95_spend"):
        grouped[col] = grouped[col].round(2)

    return grouped.sort_values("total_spend", ascending=False).reset_index(drop=True)


def compute_merchant_performance(
    tx_df: pd.DataFrame,
    merchants_df: Optional[pd.DataFrame] = None,
) -> pd.DataFrame:
    """
    Compute volume, settled value, average ticket size, success/failure/refund rates,
    and average processing latency per merchant.
    """
    df = clean_and_prepare_dataframe(tx_df)
    if df.empty:
        return pd.DataFrame()

    df = df.assign(
        is_success=(df["transaction_status"] == "SUCCESS").astype(int),
        is_failed=(df["transaction_status"] == "FAILED").astype(int),
        is_pending=(df["transaction_status"] == "PENDING").astype(int),
        settled_amount=np.where(df["transaction_status"] == "SUCCESS", df["amount"], 0.0),
        refund_flag=df["is_refund"].astype(int),
    )

    perf = df.groupby("merchant_id", as_index=False).agg(
        total_tx=("transaction_id", "count"),
        success_tx=("is_success", "sum"),
        failed_tx=("is_failed", "sum"),
        pending_tx=("is_pending", "sum"),
        refund_tx=("refund_flag", "sum"),
        gross_value=("amount", "sum"),
        settled_value=("settled_amount", "sum"),
        avg_ticket=("amount", "mean"),
        avg_processing_ms=("processing_time_ms", "mean"),
    )

    perf["success_rate_pct"] = ((perf["success_tx"] / perf["total_tx"]) * 100.0).round(2)
    perf["failure_rate_pct"] = ((perf["failed_tx"] / perf["total_tx"]) * 100.0).round(2)
    perf["refund_rate_pct"] = ((perf["refund_tx"] / perf["total_tx"]) * 100.0).round(2)

    for col in ("gross_value", "settled_value", "avg_ticket"):
        perf[col] = perf[col].round(2)
    perf["avg_processing_ms"] = perf["avg_processing_ms"].round(1)

    if merchants_df is not None and not merchants_df.empty:
        cols = [c for c in ["merchant_id", "merchant_name", "merchant_category", "city", "risk_tier"] if c in merchants_df.columns]
        perf = perf.merge(merchants_df[cols], on="merchant_id", how="left")

    return perf.sort_values("settled_value", ascending=False).reset_index(drop=True)


def compute_payment_success_rates(tx_df: pd.DataFrame) -> pd.DataFrame:
    """Analyze transaction counts, value, success/failure/pending rates, and P95 latency by payment method."""
    df = clean_and_prepare_dataframe(tx_df)
    if df.empty:
        return pd.DataFrame()

    df = df.assign(
        is_success=(df["transaction_status"] == "SUCCESS").astype(int),
        is_failed=(df["transaction_status"] == "FAILED").astype(int),
        is_pending=(df["transaction_status"] == "PENDING").astype(int),
    )

    summary = df.groupby("payment_method", as_index=False).agg(
        total_tx=("transaction_id", "count"),
        total_value=("amount", "sum"),
        success_count=("is_success", "sum"),
        failed_count=("is_failed", "sum"),
        pending_count=("is_pending", "sum"),
        avg_processing_ms=("processing_time_ms", "mean"),
        p95_processing_ms=("processing_time_ms", lambda s: float(np.percentile(s, 95))),
    )

    summary["success_rate_pct"] = ((summary["success_count"] / summary["total_tx"]) * 100.0).round(2)
    summary["failure_rate_pct"] = ((summary["failed_count"] / summary["total_tx"]) * 100.0).round(2)
    summary["pending_rate_pct"] = ((summary["pending_count"] / summary["total_tx"]) * 100.0).round(2)
    summary["total_value"] = summary["total_value"].round(2)
    summary["avg_processing_ms"] = summary["avg_processing_ms"].round(1)
    summary["p95_processing_ms"] = summary["p95_processing_ms"].round(1)

    return summary.sort_values("failure_rate_pct", ascending=False).reset_index(drop=True)


def compute_transaction_growth(tx_df: pd.DataFrame, freq: str = "D") -> pd.DataFrame:
    """
    Compute period-over-period transaction volume and value growth rates.
    `freq`: 'D' (daily), 'W' (weekly), or 'ME'/'M' (monthly).
    """
    df = clean_and_prepare_dataframe(tx_df)
    if df.empty:
        return pd.DataFrame()

    normalized_freq = "ME" if freq in ("M", "ME") else freq
    indexed = df.set_index("tx_timestamp").sort_index()

    agg = indexed.resample(normalized_freq).agg(
        tx_count=("transaction_id", "count"),
        total_value=("amount", "sum"),
        avg_ticket=("amount", "mean"),
    ).reset_index()

    agg["volume_growth_pct"] = (agg["tx_count"].pct_change() * 100.0).round(2)
    agg["value_growth_pct"] = (agg["total_value"].pct_change() * 100.0).round(2)
    agg["total_value"] = agg["total_value"].round(2)
    agg["avg_ticket"] = agg["avg_ticket"].fillna(0).round(2)
    return agg


def detect_unusual_transaction_behavior(
    tx_df: pd.DataFrame,
    z_threshold: float = 3.0,
    velocity_minutes: int = 15,
    velocity_limit: int = 4,
) -> pd.DataFrame:
    """
    Identify unusual transactions using NumPy/Pandas statistical baselines:
    - Amount Z-score > `z_threshold` within a customer's history (min 5 tx)
    - Rapid velocity >= `velocity_limit` transactions within `velocity_minutes`
    """
    df = clean_and_prepare_dataframe(tx_df)
    if df.empty:
        return pd.DataFrame()

    df = df.sort_values(["customer_id", "tx_timestamp"]).reset_index(drop=True)

    cust_stats = df.groupby("customer_id")["amount"].agg(
        cust_mean="mean",
        cust_std=lambda s: float(np.std(s, ddof=0)),
        cust_count="count",
    )
    enriched = df.merge(cust_stats, on="customer_id", how="left")

    enriched["amount_z_score"] = np.where(
        (enriched["cust_count"] >= 5) & (enriched["cust_std"] > 0),
        (enriched["amount"] - enriched["cust_mean"]) / enriched["cust_std"],
        0.0,
    ).round(2)

    # Rolling window count per customer using timestamp differences
    burst_counts = np.ones(len(enriched), dtype=int)
    ts_ns = enriched["tx_timestamp"].astype("int64").to_numpy()
    cust_vals = enriched["customer_id"].to_numpy()
    window_ns = int(velocity_minutes * 60 * 1_000_000_000)

    start_idx = 0
    for i in range(len(enriched)):
        if cust_vals[i] != cust_vals[start_idx]:
            start_idx = i
        while start_idx < i and (ts_ns[i] - ts_ns[start_idx]) > window_ns:
            start_idx += 1
        burst_counts[i] = i - start_idx + 1

    enriched["window_tx_count"] = burst_counts
    enriched["is_amount_outlier"] = enriched["amount_z_score"] > z_threshold
    enriched["is_velocity_burst"] = enriched["window_tx_count"] >= velocity_limit

    flagged = enriched[enriched["is_amount_outlier"] | enriched["is_velocity_burst"]].copy()
    return flagged.sort_values(["amount_z_score", "window_tx_count"], ascending=False).reset_index(drop=True)
