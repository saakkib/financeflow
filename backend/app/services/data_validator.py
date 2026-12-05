"""
Data validation & cleaning pipeline for financial transactions.

Never silently drops invalid records: every failed record is categorized,
recorded as a ValidationFailureRecord, and persisted to data_quality_logs.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from typing import Any, Dict, List, Optional, Set, Tuple
import uuid

import pandas as pd
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.config.logging_config import get_logger
from app.models.entities import DataQualityLog
from app.schemas.transaction import (
    DataQualityReport,
    TransactionRecordSchema,
    ValidationFailureRecord,
)

logger = get_logger("data_validator")

REQUIRED_COLUMNS = [
    "transaction_id",
    "customer_id",
    "account_id",
    "merchant_id",
    "tx_timestamp",
    "amount",
    "currency",
    "payment_method",
    "transaction_type",
    "location_city",
    "device_id",
    "channel",
    "transaction_status",
    "processing_time_ms",
]


def _serialize_raw_row(row: Dict[str, Any]) -> Dict[str, Any]:
    """Convert row dict into JSON-safe types for audit logging."""
    safe: Dict[str, Any] = {}
    for k, v in row.items():
        if pd.isna(v):
            safe[k] = None
        elif isinstance(v, (datetime, pd.Timestamp, Decimal)):
            safe[k] = str(v)
        else:
            safe[k] = v if isinstance(v, (str, int, float, bool, type(None))) else str(v)
    return safe


class TransactionDataValidator:
    """Validates and cleans incoming transaction DataFrames or record lists."""

    def __init__(
        self,
        valid_customers: Set[str],
        account_to_customer: Dict[str, str],
        valid_merchants: Set[str],
        existing_transaction_ids: Optional[Set[str]] = None,
    ) -> None:
        self.valid_customers = valid_customers
        self.account_to_customer = account_to_customer
        self.valid_merchants = valid_merchants
        self.existing_transaction_ids = set(existing_transaction_ids or set())

    def validate_dataframe(
        self,
        df: pd.DataFrame,
        batch_id: Optional[str] = None,
    ) -> Tuple[pd.DataFrame, List[ValidationFailureRecord], DataQualityReport]:
        """
        Validate all rows in `df`, returning:
        - clean_df: DataFrame of validated, typed records ready for DB insertion
        - failures: list of ValidationFailureRecord objects
        - report: DataQualityReport summary
        """
        resolved_batch_id = batch_id or f"BATCH_{uuid.uuid4().hex[:12].upper()}"
        total_received = len(df)
        failures: List[ValidationFailureRecord] = []
        valid_rows: List[dict] = []
        seen_in_batch: Set[str] = set()

        counts = {
            "duplicate": 0,
            "missing_field": 0,
            "invalid_amount": 0,
            "invalid_timestamp": 0,
            "referential_failure": 0,
        }

        now_tolerance = datetime.now(timezone.utc) + timedelta(minutes=5)

        for raw_row in df.to_dict(orient="records"):
            raw_tx_id = raw_row.get("transaction_id")
            raw_tx_str = None if pd.isna(raw_tx_id) else str(raw_tx_id).strip()

            # 1. Missing required fields
            missing_cols = [
                col
                for col in REQUIRED_COLUMNS
                if col not in raw_row or pd.isna(raw_row[col]) or str(raw_row[col]).strip() == ""
            ]
            if missing_cols:
                counts["missing_field"] += 1
                failures.append(
                    ValidationFailureRecord(
                        batch_id=resolved_batch_id,
                        raw_transaction_id=raw_tx_str,
                        failure_category="MISSING_FIELD",
                        failure_reason=f"Missing required field(s): {', '.join(missing_cols)}",
                        raw_payload=_serialize_raw_row(raw_row),
                    )
                )
                continue

            # 2. Duplicate transaction_id check
            assert raw_tx_str is not None
            if raw_tx_str in seen_in_batch or raw_tx_str in self.existing_transaction_ids:
                counts["duplicate"] += 1
                failures.append(
                    ValidationFailureRecord(
                        batch_id=resolved_batch_id,
                        raw_transaction_id=raw_tx_str,
                        failure_category="DUPLICATE_TRANSACTION",
                        failure_reason=f"Duplicate transaction_id detected: {raw_tx_str}",
                        raw_payload=_serialize_raw_row(raw_row),
                    )
                )
                continue

            # 3. Amount validation
            try:
                amt = Decimal(str(raw_row["amount"]))
                if amt <= Decimal("0") or not amt.is_finite():
                    raise ValueError("Amount must be positive")
            except (InvalidOperation, ValueError, TypeError):
                counts["invalid_amount"] += 1
                failures.append(
                    ValidationFailureRecord(
                        batch_id=resolved_batch_id,
                        raw_transaction_id=raw_tx_str,
                        failure_category="INVALID_AMOUNT",
                        failure_reason=f"Invalid transaction amount: {raw_row.get('amount')}",
                        raw_payload=_serialize_raw_row(raw_row),
                    )
                )
                continue

            # 4. Timestamp validation
            try:
                parsed_ts = pd.to_datetime(raw_row["tx_timestamp"], utc=True, errors="raise")
                py_ts = parsed_ts.to_pydatetime()
                if py_ts > now_tolerance:
                    raise ValueError(f"Future timestamp outside tolerance: {py_ts.isoformat()}")
            except Exception as exc:
                counts["invalid_timestamp"] += 1
                failures.append(
                    ValidationFailureRecord(
                        batch_id=resolved_batch_id,
                        raw_transaction_id=raw_tx_str,
                        failure_category="INVALID_TIMESTAMP",
                        failure_reason=f"Invalid timestamp: {exc}",
                        raw_payload=_serialize_raw_row(raw_row),
                    )
                )
                continue

            # 5. Referential integrity validation
            cust_id = str(raw_row["customer_id"]).strip()
            acc_id = str(raw_row["account_id"]).strip()
            merch_id = str(raw_row["merchant_id"]).strip()

            ref_errors: List[str] = []
            if cust_id not in self.valid_customers:
                ref_errors.append(f"Unknown customer_id {cust_id}")
            if acc_id not in self.account_to_customer:
                ref_errors.append(f"Unknown account_id {acc_id}")
            elif self.account_to_customer[acc_id] != cust_id:
                ref_errors.append(
                    f"Account {acc_id} belongs to {self.account_to_customer[acc_id]}, not {cust_id}"
                )
            if merch_id not in self.valid_merchants:
                ref_errors.append(f"Unknown merchant_id {merch_id}")

            if ref_errors:
                counts["referential_failure"] += 1
                failures.append(
                    ValidationFailureRecord(
                        batch_id=resolved_batch_id,
                        raw_transaction_id=raw_tx_str,
                        failure_category="REFERENTIAL_INTEGRITY",
                        failure_reason="; ".join(ref_errors),
                        raw_payload=_serialize_raw_row(raw_row),
                    )
                )
                continue

            # 6. Full Pydantic schema validation (enums, string bounds, processing_time_ms)
            candidate = {
                "transaction_id": raw_tx_str,
                "customer_id": cust_id,
                "account_id": acc_id,
                "merchant_id": merch_id,
                "tx_timestamp": py_ts,
                "amount": amt.quantize(Decimal("0.01")),
                "currency": str(raw_row["currency"]).strip().upper(),
                "payment_method": str(raw_row["payment_method"]).strip().upper(),
                "transaction_type": str(raw_row["transaction_type"]).strip().upper(),
                "location_city": str(raw_row["location_city"]).strip(),
                "device_id": str(raw_row["device_id"]).strip(),
                "channel": str(raw_row["channel"]).strip().upper(),
                "transaction_status": str(raw_row["transaction_status"]).strip().upper(),
                "processing_time_ms": int(raw_row["processing_time_ms"]),
                "is_refund": bool(raw_row.get("is_refund", False)),
                "is_simulated": bool(raw_row.get("is_simulated", True)),
            }

            try:
                validated = TransactionRecordSchema(**candidate)
            except (ValidationError, ValueError, TypeError) as exc:
                failures.append(
                    ValidationFailureRecord(
                        batch_id=resolved_batch_id,
                        raw_transaction_id=raw_tx_str,
                        failure_category="SCHEMA_VALIDATION",
                        failure_reason=str(exc),
                        raw_payload=_serialize_raw_row(raw_row),
                    )
                )
                continue

            seen_in_batch.add(validated.transaction_id)
            valid_rows.append(validated.model_dump())

        self.existing_transaction_ids.update(seen_in_batch)

        clean_df = pd.DataFrame(valid_rows)
        invalid_count = len(failures)
        valid_count = len(valid_rows)
        pass_rate = round((valid_count / total_received) * 100.0, 2) if total_received else 100.0

        report = DataQualityReport(
            batch_id=resolved_batch_id,
            total_received=total_received,
            valid_count=valid_count,
            invalid_count=invalid_count,
            duplicate_count=counts["duplicate"],
            missing_field_count=counts["missing_field"],
            invalid_amount_count=counts["invalid_amount"],
            invalid_timestamp_count=counts["invalid_timestamp"],
            referential_failure_count=counts["referential_failure"],
            validation_pass_rate=pass_rate,
            failures_sample=failures[:20],
        )

        if invalid_count > 0:
            logger.warning(
                "Batch %s validation completed: valid=%d, invalid=%d (pass_rate=%.2f%%)",
                resolved_batch_id,
                valid_count,
                invalid_count,
                pass_rate,
            )

        return clean_df, failures, report


def persist_quality_failures(db: Session, failures: List[ValidationFailureRecord]) -> int:
    """Persist quarantined validation failures into data_quality_logs."""
    if not failures:
        return 0
    objs = [
        DataQualityLog(
            batch_id=f.batch_id,
            raw_transaction_id=f.raw_transaction_id,
            failure_category=f.failure_category,
            failure_reason=f.failure_reason,
            raw_payload=f.raw_payload,
        )
        for f in failures
    ]
    db.bulk_save_objects(objs)
    db.commit()
    return len(objs)
