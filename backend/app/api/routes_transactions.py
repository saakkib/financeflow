"""Transactions explorer, detail view, and validated ingestion endpoint."""

from typing import Optional
import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import asc, desc, func, or_, select
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.entities import (
    Account,
    Customer,
    Merchant,
    Transaction,
    TransactionAlert,
    TransactionRisk,
)
from app.risk_engine.scorer import score_and_persist_single_transaction
from app.schemas.transaction import TransactionRecordSchema
from app.services.data_validator import TransactionDataValidator, persist_quality_failures

router = APIRouter(prefix="/api/v1/transactions", tags=["Transactions"])


@router.get("")
def list_transactions(
    search: Optional[str] = Query(default=None),
    status: Optional[str] = Query(default=None),
    payment_method: Optional[str] = Query(default=None),
    channel: Optional[str] = Query(default=None),
    city: Optional[str] = Query(default=None),
    min_risk: Optional[int] = Query(default=None, ge=0, le=100),
    sort_by: str = Query(default="tx_timestamp"),
    sort_order: str = Query(default="desc"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    db: Session = Depends(get_db),
):
    """Paginated, searchable, sortable transaction list joined with merchant, customer, and risk."""
    stmt = (
        select(
            Transaction.transaction_id,
            Transaction.tx_timestamp,
            Transaction.customer_id,
            Customer.full_name.label("customer_name"),
            Transaction.account_id,
            Transaction.merchant_id,
            Merchant.merchant_name,
            Merchant.merchant_category,
            Transaction.amount,
            Transaction.currency,
            Transaction.payment_method,
            Transaction.transaction_type,
            Transaction.location_city,
            Transaction.device_id,
            Transaction.channel,
            Transaction.transaction_status,
            Transaction.processing_time_ms,
            Transaction.is_refund,
            Transaction.is_simulated,
            func.coalesce(TransactionRisk.risk_score, 0).label("risk_score"),
            func.coalesce(TransactionRisk.risk_level, "LOW").label("risk_level"),
        )
        .join(Customer, Transaction.customer_id == Customer.customer_id)
        .join(Merchant, Transaction.merchant_id == Merchant.merchant_id)
        .outerjoin(TransactionRisk, Transaction.transaction_id == TransactionRisk.transaction_id)
    )

    count_stmt = (
        select(func.count(Transaction.transaction_id))
        .join(Customer, Transaction.customer_id == Customer.customer_id)
        .join(Merchant, Transaction.merchant_id == Merchant.merchant_id)
        .outerjoin(TransactionRisk, Transaction.transaction_id == TransactionRisk.transaction_id)
    )

    filters = []
    if search:
        pattern = f"%{search.strip()}%"
        filters.append(
            or_(
                Transaction.transaction_id.ilike(pattern),
                Transaction.customer_id.ilike(pattern),
                Customer.full_name.ilike(pattern),
                Merchant.merchant_name.ilike(pattern),
                Transaction.location_city.ilike(pattern),
            )
        )
    if status:
        filters.append(Transaction.transaction_status == status.upper())
    if payment_method:
        filters.append(Transaction.payment_method == payment_method.upper())
    if channel:
        filters.append(Transaction.channel == channel.upper())
    if city:
        filters.append(Transaction.location_city == city)
    if min_risk is not None:
        filters.append(func.coalesce(TransactionRisk.risk_score, 0) >= min_risk)

    for f in filters:
        stmt = stmt.where(f)
        count_stmt = count_stmt.where(f)

    total = int(db.scalar(count_stmt) or 0)

    sort_map = {
        "tx_timestamp": Transaction.tx_timestamp,
        "amount": Transaction.amount,
        "risk_score": TransactionRisk.risk_score,
        "processing_time_ms": Transaction.processing_time_ms,
        "transaction_status": Transaction.transaction_status,
    }
    sort_col = sort_map.get(sort_by, Transaction.tx_timestamp)
    order_fn = asc if sort_order.lower() == "asc" else desc

    offset = (page - 1) * page_size
    rows = db.execute(stmt.order_by(order_fn(sort_col)).offset(offset).limit(page_size)).all()

    items = [
        {
            "transaction_id": r.transaction_id,
            "tx_timestamp": r.tx_timestamp.isoformat(),
            "customer_id": r.customer_id,
            "customer_name": r.customer_name,
            "account_id": r.account_id,
            "merchant_id": r.merchant_id,
            "merchant_name": r.merchant_name,
            "merchant_category": r.merchant_category,
            "amount": float(r.amount),
            "currency": r.currency,
            "payment_method": r.payment_method,
            "transaction_type": r.transaction_type,
            "location_city": r.location_city,
            "device_id": r.device_id,
            "channel": r.channel,
            "transaction_status": r.transaction_status,
            "processing_time_ms": r.processing_time_ms,
            "is_refund": r.is_refund,
            "is_simulated": r.is_simulated,
            "risk_score": int(r.risk_score or 0),
            "risk_level": r.risk_level,
        }
        for r in rows
    ]

    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": max(1, (total + page_size - 1) // page_size),
    }


@router.get("/{transaction_id}")
def get_transaction_detail(transaction_id: str, db: Session = Depends(get_db)):
    """Fetch complete detail for one transaction including risk indicators and alert state."""
    row = db.execute(
        select(Transaction, Customer, Merchant, TransactionRisk, TransactionAlert)
        .join(Customer, Transaction.customer_id == Customer.customer_id)
        .join(Merchant, Transaction.merchant_id == Merchant.merchant_id)
        .outerjoin(TransactionRisk, Transaction.transaction_id == TransactionRisk.transaction_id)
        .outerjoin(TransactionAlert, Transaction.transaction_id == TransactionAlert.transaction_id)
        .where(Transaction.transaction_id == transaction_id)
    ).first()

    if not row:
        raise HTTPException(status_code=404, detail=f"Transaction {transaction_id} not found")

    tx, cust, merch, risk, alert = row
    return {
        "transaction": {
            "transaction_id": tx.transaction_id,
            "tx_timestamp": tx.tx_timestamp.isoformat(),
            "amount": float(tx.amount),
            "currency": tx.currency,
            "payment_method": tx.payment_method,
            "transaction_type": tx.transaction_type,
            "location_city": tx.location_city,
            "device_id": tx.device_id,
            "channel": tx.channel,
            "transaction_status": tx.transaction_status,
            "processing_time_ms": tx.processing_time_ms,
            "is_refund": tx.is_refund,
            "is_simulated": tx.is_simulated,
        },
        "customer": {
            "customer_id": cust.customer_id,
            "full_name": cust.full_name,
            "city": cust.city,
            "state": cust.state,
            "customer_segment": cust.customer_segment,
            "avg_monthly_spend": float(cust.avg_monthly_spend),
        },
        "merchant": {
            "merchant_id": merch.merchant_id,
            "merchant_name": merch.merchant_name,
            "merchant_category": merch.merchant_category,
            "city": merch.city,
            "risk_tier": merch.risk_tier,
        },
        "risk": (
            {
                "risk_score": risk.risk_score,
                "risk_level": risk.risk_level,
                "amount_anomaly_score": float(risk.amount_anomaly_score),
                "velocity_score": float(risk.velocity_score),
                "location_anomaly_score": float(risk.location_anomaly_score),
                "new_device_score": float(risk.new_device_score),
                "merchant_risk_score": float(risk.merchant_risk_score),
                "triggered_rules": risk.triggered_rules,
                "explanation": risk.explanation,
            }
            if risk
            else None
        ),
        "alert": (
            {
                "alert_id": alert.alert_id,
                "severity": alert.severity,
                "alert_status": alert.alert_status,
                "triggered_at": alert.triggered_at.isoformat(),
            }
            if alert
            else None
        ),
    }


@router.post("/ingest", status_code=201)
def ingest_transaction(payload: TransactionRecordSchema, db: Session = Depends(get_db)):
    """
    Ingest and validate a single transaction record.
    Duplicates and referential failures are logged to data_quality_logs and rejected cleanly.
    """
    valid_customers = set(db.scalars(select(Customer.customer_id)).all())
    acc_rows = db.execute(select(Account.account_id, Account.customer_id)).all()
    acc_map = {a: c for a, c in acc_rows}
    valid_merchants = set(db.scalars(select(Merchant.merchant_id)).all())
    existing_tx = set(
        db.scalars(
            select(Transaction.transaction_id).where(
                Transaction.transaction_id == payload.transaction_id
            )
        ).all()
    )

    validator = TransactionDataValidator(
        valid_customers=valid_customers,
        account_to_customer=acc_map,
        valid_merchants=valid_merchants,
        existing_transaction_ids=existing_tx,
    )
    clean_df, failures, report = validator.validate_dataframe(
        pd.DataFrame([payload.model_dump()]), batch_id="API_INGEST"
    )
    if failures:
        persist_quality_failures(db, failures)
        raise HTTPException(
            status_code=422,
            detail={
                "message": "Transaction failed data quality validation",
                "failures": [f.model_dump() for f in failures],
            },
        )

    tx = Transaction(**clean_df.iloc[0].to_dict())
    db.add(tx)
    db.commit()
    db.refresh(tx)

    risk_res = score_and_persist_single_transaction(db, tx)
    return {
        "status": "accepted",
        "transaction_id": tx.transaction_id,
        "risk_score": risk_res.risk_score,
        "risk_level": risk_res.risk_level,
        "quality_report": report.model_dump(),
    }
