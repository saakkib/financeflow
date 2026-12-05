"""Phase 2 tests: synthetic data generation, validation, and database ingestion."""

from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys

import pandas as pd
import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.database.session import Base
from app.models.entities import Account, Customer, DataQualityLog, Merchant, Transaction
from app.services.data_generator import SyntheticBankingDataGenerator
from app.services.data_validator import TransactionDataValidator, persist_quality_failures


def test_seeded_generation_is_reproducible():
    gen1 = SyntheticBankingDataGenerator(seed=123)
    gen2 = SyntheticBankingDataGenerator(seed=123)

    ds1 = gen1.generate_full_dataset(customer_count=50, merchant_count=20, transaction_count=300)
    ds2 = gen2.generate_full_dataset(customer_count=50, merchant_count=20, transaction_count=300)

    pd.testing.assert_frame_equal(ds1.merchants, ds2.merchants)
    pd.testing.assert_frame_equal(
        ds1.transactions[["transaction_id", "customer_id", "amount", "payment_method"]],
        ds2.transactions[["transaction_id", "customer_id", "amount", "payment_method"]],
    )


def test_generated_transactions_have_valid_relationships_and_inr():
    gen = SyntheticBankingDataGenerator(seed=42)
    ds = gen.generate_full_dataset(customer_count=100, merchant_count=30, transaction_count=1000)

    assert len(ds.transactions) == 1000
    assert (ds.transactions["currency"] == "INR").all()
    assert ds.transactions["customer_id"].isin(ds.customers["customer_id"]).all()
    assert ds.transactions["account_id"].isin(ds.accounts["account_id"]).all()
    assert ds.transactions["merchant_id"].isin(ds.merchants["merchant_id"]).all()

    acc_owner = dict(zip(ds.accounts["account_id"], ds.accounts["customer_id"]))
    assert all(
        acc_owner[row.account_id] == row.customer_id
        for row in ds.transactions.itertuples()
    )


def test_validator_quarantines_invalid_and_duplicate_records():
    gen = SyntheticBankingDataGenerator(seed=7)
    ds = gen.generate_full_dataset(customer_count=20, merchant_count=10, transaction_count=50)

    valid_row = ds.transactions.iloc[0].to_dict()
    duplicate_row = dict(valid_row)
    negative_amount_row = dict(valid_row, transaction_id="TXN_NEG_001", amount=-100.00)
    missing_field_row = dict(valid_row, transaction_id="TXN_MISS_001", payment_method=None)
    future_ts_row = dict(
        valid_row,
        transaction_id="TXN_FUT_001",
        tx_timestamp=datetime.now(timezone.utc) + timedelta(days=2),
    )
    wrong_owner_row = dict(valid_row, transaction_id="TXN_BAD_OWN", customer_id="CUST_UNKNOWN")

    test_df = pd.DataFrame(
        [
            valid_row,
            duplicate_row,
            negative_amount_row,
            missing_field_row,
            future_ts_row,
            wrong_owner_row,
        ]
    )

    validator = TransactionDataValidator(
        valid_customers=set(ds.customers["customer_id"]),
        account_to_customer=dict(zip(ds.accounts["account_id"], ds.accounts["customer_id"])),
        valid_merchants=set(ds.merchants["merchant_id"]),
    )

    clean_df, failures, report = validator.validate_dataframe(test_df, batch_id="TEST_DQ_001")

    assert len(clean_df) == 1
    assert report.invalid_count == 5
    assert report.duplicate_count == 1
    assert report.invalid_amount_count == 1
    assert report.missing_field_count == 1
    assert report.invalid_timestamp_count == 1
    assert report.referential_failure_count == 1
    assert len(failures) == 5


def test_database_insertion_and_quality_log_persistence(tmp_path):
    db_file = tmp_path / "test_phase2.db"
    engine = create_engine(f"sqlite:///{db_file.as_posix()}", future=True)
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    gen = SyntheticBankingDataGenerator(seed=99)
    ds = gen.generate_full_dataset(customer_count=30, merchant_count=15, transaction_count=200)

    validator = TransactionDataValidator(
        valid_customers=set(ds.customers["customer_id"]),
        account_to_customer=dict(zip(ds.accounts["account_id"], ds.accounts["customer_id"])),
        valid_merchants=set(ds.merchants["merchant_id"]),
    )
    bad_row = ds.transactions.iloc[0].to_dict()
    bad_row["transaction_id"] = "TXN_BAD_AMT"
    bad_row["amount"] = 0
    augmented = pd.concat([ds.transactions, pd.DataFrame([bad_row])], ignore_index=True)

    clean_df, failures, _ = validator.validate_dataframe(augmented, batch_id="TEST_PERSIST")

    with SessionLocal() as db:
        db.bulk_insert_mappings(Customer, ds.customers.to_dict(orient="records"))
        db.bulk_insert_mappings(Account, ds.accounts.to_dict(orient="records"))
        db.bulk_insert_mappings(Merchant, ds.merchants.to_dict(orient="records"))
        db.bulk_insert_mappings(Transaction, clean_df.to_dict(orient="records"))
        db.commit()
        persist_quality_failures(db, failures)

        tx_count = db.scalar(select(func.count(Transaction.transaction_id)))
        dq_count = db.scalar(select(func.count(DataQualityLog.quality_log_id)))

    assert tx_count == 200
    assert dq_count == 1
