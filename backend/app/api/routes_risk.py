"""Risk Monitoring and Alert Queue endpoints."""

from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.entities import (
    Customer,
    Merchant,
    Transaction,
    TransactionAlert,
    TransactionInvestigation,
    TransactionRisk,
)

router = APIRouter(prefix="/api/v1/risk", tags=["Risk Monitoring"])


@router.get("/summary")
def get_risk_summary(db: Session = Depends(get_db)):
    """Risk counts, distribution by level, daily trend, high-risk categories & segments."""
    dist_rows = db.execute(
        select(
            TransactionRisk.risk_level,
            func.count(TransactionRisk.risk_id).label("count"),
            func.coalesce(func.avg(TransactionRisk.risk_score), 0).label("avg_score"),
        )
        .group_by(TransactionRisk.risk_level)
    ).all()

    dist_map = {r.risk_level: int(r.count) for r in dist_rows}
    distribution = [
        {"risk_level": lvl, "count": dist_map.get(lvl, 0)}
        for lvl in ("LOW", "MEDIUM", "HIGH", "CRITICAL")
    ]

    high_risk_count = dist_map.get("HIGH", 0) + dist_map.get("CRITICAL", 0)
    critical_count = dist_map.get("CRITICAL", 0)
    open_alerts = int(
        db.scalar(
            select(func.count(TransactionAlert.alert_id)).where(
                TransactionAlert.alert_status.in_(["OPEN", "UNDER_REVIEW", "ESCALATED"])
            )
        )
        or 0
    )

    # Risk trend by day
    day_expr = func.date(Transaction.tx_timestamp)
    trend_rows = db.execute(
        select(
            day_expr.label("date"),
            func.avg(TransactionRisk.risk_score).label("avg_risk"),
            func.sum(case((TransactionRisk.risk_score >= 60, 1), else_=0)).label("high_risk_tx"),
        )
        .join(TransactionRisk, Transaction.transaction_id == TransactionRisk.transaction_id)
        .group_by(day_expr)
        .order_by(day_expr.asc())
    ).all()
    risk_trend = [
        {
            "date": str(r.date),
            "avg_risk_score": round(float(r.avg_risk or 0), 2),
            "high_risk_count": int(r.high_risk_tx or 0),
        }
        for r in trend_rows[-60:]
    ]

    # High-risk merchant categories
    cat_rows = db.execute(
        select(
            Merchant.merchant_category,
            func.count(Transaction.transaction_id).label("total_tx"),
            func.sum(case((TransactionRisk.risk_score >= 60, 1), else_=0)).label("flagged_tx"),
            func.avg(TransactionRisk.risk_score).label("avg_score"),
        )
        .join(Merchant, Transaction.merchant_id == Merchant.merchant_id)
        .join(TransactionRisk, Transaction.transaction_id == TransactionRisk.transaction_id)
        .group_by(Merchant.merchant_category)
        .order_by(func.avg(TransactionRisk.risk_score).desc())
    ).all()
    by_category = [
        {
            "category": r.merchant_category,
            "total_tx": int(r.total_tx),
            "flagged_tx": int(r.flagged_tx or 0),
            "avg_risk_score": round(float(r.avg_score or 0), 2),
            "flagged_rate_pct": round((int(r.flagged_tx or 0) / int(r.total_tx)) * 100.0, 2)
            if r.total_tx
            else 0.0,
        }
        for r in cat_rows
    ]

    # High-risk customer segments
    seg_rows = db.execute(
        select(
            Customer.customer_segment,
            func.count(Transaction.transaction_id).label("total_tx"),
            func.sum(case((TransactionRisk.risk_score >= 60, 1), else_=0)).label("flagged_tx"),
            func.avg(TransactionRisk.risk_score).label("avg_score"),
        )
        .join(Customer, Transaction.customer_id == Customer.customer_id)
        .join(TransactionRisk, Transaction.transaction_id == TransactionRisk.transaction_id)
        .group_by(Customer.customer_segment)
        .order_by(func.avg(TransactionRisk.risk_score).desc())
    ).all()
    by_segment = [
        {
            "segment": r.customer_segment,
            "total_tx": int(r.total_tx),
            "flagged_tx": int(r.flagged_tx or 0),
            "avg_risk_score": round(float(r.avg_score or 0), 2),
        }
        for r in seg_rows
    ]

    return {
        "kpis": {
            "high_risk_transactions": high_risk_count,
            "critical_alerts": critical_count,
            "open_alerts": open_alerts,
            "total_scored": sum(dist_map.values()),
        },
        "distribution": distribution,
        "risk_trend": risk_trend,
        "by_category": by_category,
        "by_segment": by_segment,
    }


@router.get("/alerts")
def get_alert_queue(
    severity: Optional[str] = Query(default=None),
    status: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    """Alert investigation queue joined with transaction, customer, merchant, and investigation ID."""
    stmt = (
        select(
            TransactionAlert.alert_id,
            TransactionAlert.transaction_id,
            TransactionAlert.customer_id,
            Customer.full_name.label("customer_name"),
            TransactionAlert.risk_score,
            TransactionAlert.severity,
            TransactionAlert.alert_reason,
            TransactionAlert.alert_status,
            TransactionAlert.triggered_at,
            Transaction.amount,
            Transaction.payment_method,
            Transaction.location_city,
            Merchant.merchant_name,
            Merchant.merchant_category,
            TransactionRisk.triggered_rules,
            TransactionInvestigation.investigation_id,
        )
        .join(Customer, TransactionAlert.customer_id == Customer.customer_id)
        .join(Transaction, TransactionAlert.transaction_id == Transaction.transaction_id)
        .join(Merchant, Transaction.merchant_id == Merchant.merchant_id)
        .outerjoin(TransactionRisk, TransactionAlert.transaction_id == TransactionRisk.transaction_id)
        .outerjoin(TransactionInvestigation, TransactionAlert.alert_id == TransactionInvestigation.alert_id)
    )

    if severity:
        stmt = stmt.where(TransactionAlert.severity == severity.upper())
    if status:
        stmt = stmt.where(TransactionAlert.alert_status == status.upper())

    rows = db.execute(
        stmt.order_by(TransactionAlert.risk_score.desc(), TransactionAlert.triggered_at.desc()).limit(limit)
    ).all()

    return {
        "alerts": [
            {
                "alert_id": r.alert_id,
                "investigation_id": r.investigation_id,
                "transaction_id": r.transaction_id,
                "customer_id": r.customer_id,
                "customer_name": r.customer_name,
                "risk_score": r.risk_score,
                "severity": r.severity,
                "alert_reason": r.alert_reason,
                "alert_status": r.alert_status,
                "triggered_at": r.triggered_at.isoformat(),
                "amount": float(r.amount),
                "payment_method": r.payment_method,
                "location_city": r.location_city,
                "merchant_name": r.merchant_name,
                "merchant_category": r.merchant_category,
                "triggered_rules": r.triggered_rules or [],
            }
            for r in rows
        ]
    }
