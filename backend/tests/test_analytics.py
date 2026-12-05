"""Phase 3 tests: SQL catalog integrity, Pandas/NumPy analytics, and DB-backed insights."""

from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys

import pandas as pd
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.analytics.financial_analytics import (
    compute_customer_spending_stats,
    compute_merchant_performance,
    compute_payment_success_rates,
    compute_transaction_growth,
    detect_unusual_transaction_behavior,
)
from app.analytics.insights_engine import generate_business_insights
from app.analytics.sql_runner import load_sql_catalog
from app.database.session import Base
from app.models.entities import Account, Customer, Merchant, Transaction
from app.services.data_generator import SyntheticBankingDataGenerator


def test_sql_catalog_has_at_least_20_documented_queries():
    catalog = load_sql_catalog()
    assert len(catalog) >= 20
    expected_files = {
        "transaction_analytics.sql",
        "customer_analytics.sql",
        "merchant_analytics.sql",
        "operational_analytics.sql",
        "risk_analytics.sql",
    }
    found_files = {spec.source_file for spec in catalog.values()}
    assert expected_files == found_files
    for qid, spec in catalog.items():
        assert spec.business_question, f"{qid} is missing a business question comment"
        assert "SELECT" in spec.sql.upper(), f"{qid} does not contain SQL"


def test_financial_analytics_calculations_are_accurate():
    now = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)
    tx_df = pd.DataFrame(
        [
            {
                "transaction_id": "T1",
                "customer_id": "C1",
                "account_id": "A1",
                "merchant_id": "M1",
                "tx_timestamp": now - timedelta(days=1),
                "amount": 1000.0,
                "currency": "INR",
                "payment_method": "UPI",
                "transaction_type": "DEBIT",
                "location_city": "Mumbai",
                "device_id": "D1",
                "channel": "MOBILE",
                "transaction_status": "SUCCESS",
                "processing_time_ms": 150,
                "is_refund": False,
            },
            {
                "transaction_id": "T2",
                "customer_id": "C1",
                "account_id": "A1",
                "merchant_id": "M1",
                "tx_timestamp": now - timedelta(days=1, minutes=-1),
                "amount": 3000.0,
                "currency": "INR",
                "payment_method": "UPI",
                "transaction_type": "DEBIT",
                "location_city": "Mumbai",
                "device_id": "D1",
                "channel": "MOBILE",
                "transaction_status": "FAILED",
                "processing_time_ms": 900,
                "is_refund": False,
            },
            {
                "transaction_id": "T3",
                "customer_id": "C1",
                "account_id": "A1",
                "merchant_id": "M2",
                "tx_timestamp": now,
                "amount": 2000.0,
                "currency": "INR",
                "payment_method": "CREDIT_CARD",
                "transaction_type": "DEBIT",
                "location_city": "Delhi",
                "device_id": "D1",
                "channel": "WEB",
                "transaction_status": "SUCCESS",
                "processing_time_ms": 300,
                "is_refund": False,
            },
        ]
    )

    cust_stats = compute_customer_spending_stats(tx_df)
    assert len(cust_stats) == 1
    assert cust_stats.loc[0, "tx_count"] == 2  # Only SUCCESS DEBIT counted
    assert cust_stats.loc[0, "total_spend"] == 3000.0
    assert cust_stats.loc[0, "mean_spend"] == 1500.0

    merch_perf = compute_merchant_performance(tx_df)
    m1_row = merch_perf[merch_perf["merchant_id"] == "M1"].iloc[0]
    assert m1_row["total_tx"] == 2
    assert m1_row["success_rate_pct"] == 50.0
    assert m1_row["failure_rate_pct"] == 50.0
    assert m1_row["settled_value"] == 1000.0

    pay_rates = compute_payment_success_rates(tx_df)
    upi_row = pay_rates[pay_rates["payment_method"] == "UPI"].iloc[0]
    assert upi_row["failure_rate_pct"] == 50.0

    growth = compute_transaction_growth(tx_df, freq="D")
    assert len(growth) == 2
    assert growth.loc[1, "volume_growth_pct"] == -50.0


def test_detect_unusual_behavior_flags_outlier_and_velocity():
    base_ts = datetime(2026, 12, 1, 10, 0, tzinfo=timezone.utc)
    rows = []
    # 10 normal transactions spaced 1 day apart around INR 500
    for i in range(10):
        rows.append(
            {
                "transaction_id": f"NORM_{i}",
                "customer_id": "C_TEST",
                "account_id": "A_TEST",
                "merchant_id": "M_TEST",
                "tx_timestamp": base_ts + timedelta(days=i),
                "amount": 500.0 + (i * 10),
                "currency": "INR",
                "payment_method": "UPI",
                "transaction_type": "DEBIT",
                "location_city": "Mumbai",
                "device_id": "DEV_1",
                "channel": "MOBILE",
                "transaction_status": "SUCCESS",
                "processing_time_ms": 150,
            }
        )
    # Burst + huge amount spike
    for j in range(4):
        rows.append(
            {
                "transaction_id": f"BURST_{j}",
                "customer_id": "C_TEST",
                "account_id": "A_TEST",
                "merchant_id": "M_TEST",
                "tx_timestamp": base_ts + timedelta(days=12, minutes=j),
                "amount": 50000.0 if j == 3 else 600.0,
                "currency": "INR",
                "payment_method": "UPI",
                "transaction_type": "DEBIT",
                "location_city": "Mumbai",
                "device_id": "DEV_1",
                "channel": "MOBILE",
                "transaction_status": "SUCCESS",
                "processing_time_ms": 150,
            }
        )

    flagged = detect_unusual_transaction_behavior(pd.DataFrame(rows))
    assert "BURST_3" in set(flagged["transaction_id"])
    assert bool(flagged[flagged["transaction_id"] == "BURST_3"].iloc[0]["is_amount_outlier"])
    assert bool(flagged[flagged["transaction_id"] == "BURST_3"].iloc[0]["is_velocity_burst"])


def test_insights_engine_generates_grounded_observations(tmp_path):
    db_file = tmp_path / "test_insights.db"
    engine = create_engine(f"sqlite:///{db_file.as_posix()}", future=True)
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    gen = SyntheticBankingDataGenerator(seed=21)
    ds = gen.generate_full_dataset(customer_count=50, merchant_count=20, transaction_count=1500)

    with SessionLocal() as db:
        db.bulk_insert_mappings(Customer, ds.customers.to_dict(orient="records"))
        db.bulk_insert_mappings(Account, ds.accounts.to_dict(orient="records"))
        db.bulk_insert_mappings(Merchant, ds.merchants.to_dict(orient="records"))
        db.bulk_insert_mappings(Transaction, ds.transactions.to_dict(orient="records"))
        db.commit()

        insights = generate_business_insights(db)

    ids = {ins["insight_id"] for ins in insights}
    assert "VOLUME_GROWTH_7D" in ids
    assert "FAILURE_CONCENTRATION" in ids
    assert "TOP_MERCHANT_CATEGORY" in ids
    for ins in insights:
        assert ins["caveat"]
        assert ins["metric_value"]
