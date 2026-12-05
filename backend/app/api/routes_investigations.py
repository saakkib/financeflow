"""Investigation Center endpoints with persistent status workflow & audit logs."""

from datetime import datetime, timezone
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.entities import (
    Customer,
    InvestigationAuditLog,
    Merchant,
    Transaction,
    TransactionAlert,
    TransactionInvestigation,
    TransactionRisk,
)

router = APIRouter(prefix="/api/v1/investigations", tags=["Investigation Center"])

InvestigationStatus = Literal["OPEN", "UNDER_REVIEW", "ESCALATED", "RESOLVED", "FALSE_POSITIVE"]


class InvestigationUpdateRequest(BaseModel):
    """Payload to update an analyst investigation case."""

    status: InvestigationStatus
    assigned_analyst: Optional[str] = Field(default=None, min_length=2, max_length=80)
    outcome: Optional[str] = Field(default=None, max_length=64)
    analyst_notes: Optional[str] = Field(default=None, max_length=4000)
    changed_by: str = Field(default="Analyst", min_length=2, max_length=80)


@router.get("")
def list_investigations(
    status: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    """List analyst investigation cases ordered by risk score and recency."""
    stmt = (
        select(
            TransactionInvestigation,
            TransactionAlert,
            Transaction,
            Customer,
            Merchant,
        )
        .join(TransactionAlert, TransactionInvestigation.alert_id == TransactionAlert.alert_id)
        .join(Transaction, TransactionInvestigation.transaction_id == Transaction.transaction_id)
        .join(Customer, Transaction.customer_id == Customer.customer_id)
        .join(Merchant, Transaction.merchant_id == Merchant.merchant_id)
    )
    if status:
        stmt = stmt.where(TransactionInvestigation.status == status.upper())

    rows = db.execute(
        stmt.order_by(TransactionAlert.risk_score.desc(), TransactionInvestigation.opened_at.desc()).limit(limit)
    ).all()

    return {
        "investigations": [
            {
                "investigation_id": inv.investigation_id,
                "alert_id": inv.alert_id,
                "transaction_id": inv.transaction_id,
                "assigned_analyst": inv.assigned_analyst,
                "status": inv.status,
                "outcome": inv.outcome,
                "analyst_notes": inv.analyst_notes,
                "opened_at": inv.opened_at.isoformat(),
                "resolved_at": inv.resolved_at.isoformat() if inv.resolved_at else None,
                "risk_score": alert.risk_score,
                "severity": alert.severity,
                "amount": float(tx.amount),
                "payment_method": tx.payment_method,
                "location_city": tx.location_city,
                "customer_id": cust.customer_id,
                "customer_name": cust.full_name,
                "merchant_name": merch.merchant_name,
                "merchant_category": merch.merchant_category,
            }
            for inv, alert, tx, cust, merch in rows
        ]
    }


@router.get("/{investigation_id}")
def get_investigation_detail(investigation_id: str, db: Session = Depends(get_db)):
    """Full investigation case: transaction, risk indicators, customer history, and audit log."""
    row = db.execute(
        select(
            TransactionInvestigation,
            TransactionAlert,
            Transaction,
            Customer,
            Merchant,
            TransactionRisk,
        )
        .join(TransactionAlert, TransactionInvestigation.alert_id == TransactionAlert.alert_id)
        .join(Transaction, TransactionInvestigation.transaction_id == Transaction.transaction_id)
        .join(Customer, Transaction.customer_id == Customer.customer_id)
        .join(Merchant, Transaction.merchant_id == Merchant.merchant_id)
        .outerjoin(TransactionRisk, Transaction.transaction_id == TransactionRisk.transaction_id)
        .where(TransactionInvestigation.investigation_id == investigation_id)
    ).first()

    if not row:
        raise HTTPException(status_code=404, detail=f"Investigation {investigation_id} not found")

    inv, alert, tx, cust, merch, risk = row

    recent_cust_tx = db.execute(
        select(
            Transaction.transaction_id,
            Transaction.tx_timestamp,
            Transaction.amount,
            Transaction.payment_method,
            Transaction.location_city,
            Transaction.device_id,
            Transaction.transaction_status,
            Merchant.merchant_name,
        )
        .join(Merchant, Transaction.merchant_id == Merchant.merchant_id)
        .where(Transaction.customer_id == cust.customer_id)
        .order_by(Transaction.tx_timestamp.desc())
        .limit(15)
    ).all()

    audit_rows = db.scalars(
        select(InvestigationAuditLog)
        .where(InvestigationAuditLog.investigation_id == investigation_id)
        .order_by(InvestigationAuditLog.changed_at.desc())
    ).all()

    return {
        "investigation": {
            "investigation_id": inv.investigation_id,
            "alert_id": inv.alert_id,
            "transaction_id": inv.transaction_id,
            "assigned_analyst": inv.assigned_analyst,
            "status": inv.status,
            "outcome": inv.outcome,
            "analyst_notes": inv.analyst_notes,
            "opened_at": inv.opened_at.isoformat(),
            "resolved_at": inv.resolved_at.isoformat() if inv.resolved_at else None,
        },
        "alert": {
            "alert_id": alert.alert_id,
            "risk_score": alert.risk_score,
            "severity": alert.severity,
            "alert_reason": alert.alert_reason,
            "alert_status": alert.alert_status,
            "triggered_at": alert.triggered_at.isoformat(),
        },
        "transaction": {
            "transaction_id": tx.transaction_id,
            "tx_timestamp": tx.tx_timestamp.isoformat(),
            "amount": float(tx.amount),
            "currency": tx.currency,
            "payment_method": tx.payment_method,
            "channel": tx.channel,
            "location_city": tx.location_city,
            "device_id": tx.device_id,
            "transaction_status": tx.transaction_status,
            "processing_time_ms": tx.processing_time_ms,
        },
        "customer": {
            "customer_id": cust.customer_id,
            "full_name": cust.full_name,
            "city": cust.city,
            "customer_segment": cust.customer_segment,
            "avg_monthly_spend": float(cust.avg_monthly_spend),
        },
        "merchant": {
            "merchant_id": merch.merchant_id,
            "merchant_name": merch.merchant_name,
            "merchant_category": merch.merchant_category,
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
        "customer_recent_history": [
            {
                "transaction_id": r.transaction_id,
                "tx_timestamp": r.tx_timestamp.isoformat(),
                "amount": float(r.amount),
                "payment_method": r.payment_method,
                "location_city": r.location_city,
                "device_id": r.device_id,
                "transaction_status": r.transaction_status,
                "merchant_name": r.merchant_name,
            }
            for r in recent_cust_tx
        ],
        "audit_history": [
            {
                "audit_id": a.audit_id,
                "changed_by": a.changed_by,
                "previous_status": a.previous_status,
                "new_status": a.new_status,
                "action_type": a.action_type,
                "note_snapshot": a.note_snapshot,
                "changed_at": a.changed_at.isoformat(),
            }
            for a in audit_rows
        ],
    }


@router.patch("/{investigation_id}")
def update_investigation(
    investigation_id: str,
    payload: InvestigationUpdateRequest,
    db: Session = Depends(get_db),
):
    """Update investigation status/notes/outcome, sync linked alert, and append audit trail."""
    inv = db.get(TransactionInvestigation, investigation_id)
    if not inv:
        raise HTTPException(status_code=404, detail=f"Investigation {investigation_id} not found")

    prev_status = inv.status
    inv.status = payload.status
    if payload.assigned_analyst is not None:
        inv.assigned_analyst = payload.assigned_analyst
    if payload.outcome is not None:
        inv.outcome = payload.outcome
    if payload.analyst_notes is not None:
        inv.analyst_notes = payload.analyst_notes

    if payload.status in ("RESOLVED", "FALSE_POSITIVE"):
        inv.resolved_at = datetime.now(timezone.utc)
    elif inv.resolved_at is not None:
        inv.resolved_at = None

    alert = db.get(TransactionAlert, inv.alert_id)
    if alert:
        alert.alert_status = payload.status

    audit_entry = InvestigationAuditLog(
        investigation_id=inv.investigation_id,
        changed_by=payload.changed_by,
        previous_status=prev_status,
        new_status=payload.status,
        action_type="STATUS_AND_NOTE_UPDATE" if payload.analyst_notes is not None else "STATUS_UPDATE",
        note_snapshot=payload.analyst_notes if payload.analyst_notes is not None else f"Outcome: {inv.outcome or 'Pending'}",
    )
    db.add(audit_entry)
    db.commit()
    db.refresh(inv)

    return {
        "status": "updated",
        "investigation_id": inv.investigation_id,
        "new_status": inv.status,
        "outcome": inv.outcome,
        "assigned_analyst": inv.assigned_analyst,
    }
