"""
Phase 2 Historical Data Engineering Pipeline.

Generates synthetic customers, accounts, merchants, and 100,000+ transactions,
runs the validation & cleaning pipeline, loads records into PostgreSQL (or
documented SQLite fallback), saves sample CSVs, and prints a data quality report.

Run from backend/:
    python -m app.services.ingestion_pipeline --count 100000
"""

from __future__ import annotations

import argparse
from pathlib import Path
import time
from typing import Dict, List

import pandas as pd
from sqlalchemy import func, select

from app.config.logging_config import configure_logging, get_logger
from app.config.settings import PROJECT_ROOT, get_settings
from app.database.session import get_session_factory, initialize_database
from app.models.entities import (
    Account,
    Customer,
    InvestigationAuditLog,
    Merchant,
    Transaction,
    TransactionAlert,
    TransactionInvestigation,
    TransactionRisk,
)
from app.risk_engine.scorer import score_unscored_transactions
from app.schemas.transaction import DataQualityReport
from app.services.data_generator import SyntheticBankingDataGenerator
from app.services.data_validator import TransactionDataValidator, persist_quality_failures

logger = get_logger("ingestion_pipeline")


def _bulk_insert_records(session, model_cls, records: List[dict], chunk_size: int = 5000) -> int:
    """Insert dictionaries in memory-bounded chunks using SQLAlchemy core bulk insert."""
    total = 0
    for start in range(0, len(records), chunk_size):
        chunk = records[start : start + chunk_size]
        session.bulk_insert_mappings(model_cls, chunk)
        session.commit()
        total += len(chunk)
    return total


def run_historical_ingestion(
    tx_count: int | None = None,
    seed: int | None = None,
    force_reload: bool = False,
    customer_count: int | None = None,
    merchant_count: int | None = None,
) -> Dict[str, object]:
    """Execute end-to-end historical generation, validation, and database load."""
    settings = get_settings()
    configure_logging(settings.log_level)

    resolved_count = tx_count if tx_count is not None else settings.historical_tx_count
    resolved_seed = seed if seed is not None else settings.generator_seed

    t0 = time.perf_counter()
    dialect = initialize_database(PROJECT_ROOT)
    SessionLocal = get_session_factory()

    with SessionLocal() as db:
        existing_tx = db.scalar(select(func.count(Transaction.transaction_id))) or 0
        if existing_tx > 0 and not force_reload:
            logger.info(
                "Database already contains %d transactions (dialect=%s). Skipping bulk reload.",
                existing_tx,
                dialect,
            )
            return {
                "status": "skipped_existing",
                "dialect": dialect,
                "existing_transactions": existing_tx,
            }

        if force_reload and existing_tx > 0:
            logger.info("Force reload requested: clearing existing records in dependency order.")
            db.query(InvestigationAuditLog).delete()
            db.query(TransactionInvestigation).delete()
            db.query(TransactionAlert).delete()
            db.query(TransactionRisk).delete()
            db.query(Transaction).delete()
            db.query(Account).delete()
            db.query(Merchant).delete()
            db.query(Customer).delete()
            db.commit()

        resolved_customers = customer_count if customer_count is not None else (
            350 if resolved_count <= 5000 else 2500
        )
        resolved_merchants = merchant_count if merchant_count is not None else (
            80 if resolved_count <= 5000 else 250
        )
        generator = SyntheticBankingDataGenerator(seed=resolved_seed)
        entities = generator.generate_full_dataset(
            customer_count=resolved_customers,
            merchant_count=resolved_merchants,
            transaction_count=resolved_count,
        )

        # Persist reference dimensions first
        _bulk_insert_records(db, Customer, entities.customers.to_dict(orient="records"))
        _bulk_insert_records(db, Account, entities.accounts.to_dict(orient="records"))
        _bulk_insert_records(db, Merchant, entities.merchants.to_dict(orient="records"))
        logger.info(
            "Inserted entities: customers=%d, accounts=%d, merchants=%d",
            len(entities.customers),
            len(entities.accounts),
            len(entities.merchants),
        )

        # Save raw snapshot & sample CSV for reproducibility and inspection
        raw_dir = PROJECT_ROOT / "data" / "raw"
        samples_dir = PROJECT_ROOT / "data" / "samples"
        raw_dir.mkdir(parents=True, exist_ok=True)
        samples_dir.mkdir(parents=True, exist_ok=True)
        entities.transactions.head(1000).to_csv(
            samples_dir / "transactions_sample.csv", index=False
        )

        # Validate transactions before insertion
        validator = TransactionDataValidator(
            valid_customers=set(entities.customers["customer_id"]),
            account_to_customer=dict(
                zip(entities.accounts["account_id"], entities.accounts["customer_id"])
            ),
            valid_merchants=set(entities.merchants["merchant_id"]),
        )
        clean_df, failures, report = validator.validate_dataframe(
            entities.transactions, batch_id="HIST_SEED_001"
        )
        if failures:
            persist_quality_failures(db, failures)

        clean_records = clean_df.to_dict(orient="records")
        inserted_tx = _bulk_insert_records(db, Transaction, clean_records, chunk_size=5000)

        risk_summary = score_unscored_transactions(db, batch_size=5000)

        elapsed = round(time.perf_counter() - t0, 2)
        logger.info(
            "Historical ingestion complete: inserted=%d, invalid=%d, risk_scored=%d, alerts=%d, dialect=%s, elapsed=%.2fs",
            inserted_tx,
            report.invalid_count,
            risk_summary["scored"],
            risk_summary["alerts_created"],
            dialect,
            elapsed,
        )

        return {
            "status": "completed",
            "dialect": dialect,
            "customers_inserted": len(entities.customers),
            "accounts_inserted": len(entities.accounts),
            "merchants_inserted": len(entities.merchants),
            "transactions_inserted": inserted_tx,
            "risk_summary": risk_summary,
            "quality_report": report.model_dump(),
            "elapsed_seconds": elapsed,
        }


def main() -> None:
    parser = argparse.ArgumentParser(description="FinanceFlow Historical Data Ingestion Pipeline")
    parser.add_argument("--count", type=int, default=None, help="Number of historical transactions")
    parser.add_argument("--seed", type=int, default=None, help="Random seed")
    parser.add_argument("--force", action="store_true", help="Clear and reload existing tables")
    args = parser.parse_args()

    result = run_historical_ingestion(
        tx_count=args.count,
        seed=args.seed,
        force_reload=args.force,
    )
    print(pd.Series(result).to_string())


if __name__ == "__main__":
    main()
