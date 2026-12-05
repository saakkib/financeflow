"""Executive Overview KPIs and Automated Business Insights endpoints."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.analytics.insights_engine import generate_business_insights
from app.config.settings import get_settings
from app.database.session import get_db
from app.models.entities import Merchant, Transaction, TransactionAlert, TransactionRisk

router = APIRouter(prefix="/api/v1", tags=["Overview & Insights"])


@router.get("/overview")
def get_executive_overview(
    days: int = Query(default=90, ge=1, le=365),
    db: Session = Depends(get_db),
):
    """
    Compute all Executive Overview KPIs and chart series directly from the
    database—never hardcoded.
    """
    settings = get_settings()
    totals = db.execute(
        select(
            func.count(Transaction.transaction_id),
            func.coalesce(func.sum(Transaction.amount), 0),
            func.sum(case((Transaction.transaction_status == "SUCCESS", 1), else_=0)),
            func.sum(case((Transaction.transaction_status == "FAILED", 1), else_=0)),
            func.sum(case((Transaction.transaction_status == "PENDING", 1), else_=0)),
            func.coalesce(func.avg(Transaction.amount), 0),
            func.coalesce(func.avg(Transaction.processing_time_ms), 0),
        )
    ).one()

    total_tx = int(totals[0] or 0)
    total_val = float(totals[1] or 0)
    success_tx = int(totals[2] or 0)
    failed_tx = int(totals[3] or 0)
    pending_tx = int(totals[4] or 0)
    avg_tx_val = float(totals[5] or 0)
    avg_proc_ms = float(totals[6] or 0)

    high_risk_alerts = (
        db.scalar(
            select(func.count(TransactionAlert.alert_id)).where(
                TransactionAlert.alert_status.in_(["OPEN", "UNDER_REVIEW", "ESCALATED"])
            )
        )
        or 0
    )
    high_risk_tx = (
        db.scalar(
            select(func.count(TransactionRisk.risk_id)).where(
                TransactionRisk.risk_score >= settings.risk_threshold_high
            )
        )
        or 0
    )

    success_rate = round((success_tx / total_tx) * 100.0, 2) if total_tx else 0.0

    # Daily time-series (works across both PostgreSQL and SQLite via func.date)
    day_expr = func.date(Transaction.tx_timestamp)
    daily_rows = db.execute(
        select(
            day_expr.label("day"),
            func.count(Transaction.transaction_id).label("tx_count"),
            func.coalesce(func.sum(Transaction.amount), 0).label("tx_value"),
            func.sum(case((Transaction.transaction_status == "SUCCESS", 1), else_=0)).label("success_count"),
            func.sum(case((Transaction.transaction_status == "FAILED", 1), else_=0)).label("failed_count"),
        )
        .group_by(day_expr)
        .order_by(day_expr.asc())
    ).all()

    daily_series = [
        {
            "date": str(r.day),
            "transactions": int(r.tx_count),
            "value": round(float(r.tx_value), 2),
            "success": int(r.success_count or 0),
            "failed": int(r.failed_count or 0),
        }
        for r in daily_rows[-days:]
    ]

    # Payment method volume
    method_rows = db.execute(
        select(
            Transaction.payment_method,
            func.count(Transaction.transaction_id).label("count"),
            func.coalesce(func.sum(Transaction.amount), 0).label("value"),
            func.sum(case((Transaction.transaction_status == "FAILED", 1), else_=0)).label("failed"),
        )
        .group_by(Transaction.payment_method)
        .order_by(func.count(Transaction.transaction_id).desc())
    ).all()
    by_payment_method = [
        {
            "payment_method": r.payment_method,
            "count": int(r.count),
            "value": round(float(r.value), 2),
            "failure_rate_pct": round((int(r.failed or 0) / int(r.count)) * 100.0, 2) if r.count else 0.0,
        }
        for r in method_rows
    ]

    # Merchant category volume
    cat_rows = db.execute(
        select(
            Merchant.merchant_category,
            func.count(Transaction.transaction_id).label("count"),
            func.coalesce(func.sum(Transaction.amount), 0).label("value"),
        )
        .join(Merchant, Transaction.merchant_id == Merchant.merchant_id)
        .group_by(Merchant.merchant_category)
        .order_by(func.sum(Transaction.amount).desc())
    ).all()
    by_merchant_category = [
        {
            "category": r.merchant_category,
            "count": int(r.count),
            "value": round(float(r.value), 2),
        }
        for r in cat_rows
    ]

    # Regional distribution
    city_rows = db.execute(
        select(
            Transaction.location_city,
            func.count(Transaction.transaction_id).label("count"),
            func.coalesce(func.sum(Transaction.amount), 0).label("value"),
        )
        .group_by(Transaction.location_city)
        .order_by(func.count(Transaction.transaction_id).desc())
    ).all()
    by_region = [
        {
            "city": r.location_city,
            "count": int(r.count),
            "value": round(float(r.value), 2),
        }
        for r in city_rows
    ]

    return {
        "kpis": {
            "total_transactions": total_tx,
            "total_transaction_value": round(total_val, 2),
            "successful_transactions": success_tx,
            "failed_transactions": failed_tx,
            "pending_transactions": pending_tx,
            "success_rate_pct": success_rate,
            "average_transaction_value": round(avg_tx_val, 2),
            "average_processing_time_ms": round(avg_proc_ms, 1),
            "open_high_risk_alerts": int(high_risk_alerts),
            "high_risk_transactions": int(high_risk_tx),
        },
        "status_distribution": [
            {"status": "SUCCESS", "count": success_tx},
            {"status": "FAILED", "count": failed_tx},
            {"status": "PENDING", "count": pending_tx},
        ],
        "daily_series": daily_series,
        "by_payment_method": by_payment_method,
        "by_merchant_category": by_merchant_category,
        "by_region": by_region,
        "is_simulated_environment": True,
    }


@router.get("/insights")
def get_business_insights(db: Session = Depends(get_db)):
    """Return data-driven management insights derived strictly from live database metrics."""
    return {"insights": generate_business_insights(db)}
