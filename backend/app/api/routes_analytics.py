"""Analytics endpoints for Transactions, Customers, Merchants, and SQL Query Catalog."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.analytics.sql_runner import execute_named_query, load_sql_catalog
from app.database.session import get_db, get_engine_and_kind
from app.models.entities import Customer, Merchant, Transaction, TransactionRisk

router = APIRouter(prefix="/api/v1/analytics", tags=["Analytics"])


@router.get("/transactions")
def get_transaction_analytics(db: Session = Depends(get_db)):
    """Daily trends, monthly trends, hourly distribution, channel & category comparisons."""
    day_expr = func.date(Transaction.tx_timestamp)
    daily = db.execute(
        select(
            day_expr.label("date"),
            func.count(Transaction.transaction_id).label("tx_count"),
            func.coalesce(func.sum(Transaction.amount), 0).label("total_value"),
            func.coalesce(func.avg(Transaction.amount), 0).label("avg_ticket"),
            func.sum(case((Transaction.transaction_status == "SUCCESS", 1), else_=0)).label("success_count"),
            func.sum(case((Transaction.transaction_status == "FAILED", 1), else_=0)).label("failed_count"),
        )
        .group_by(day_expr)
        .order_by(day_expr.asc())
    ).all()

    daily_list = []
    prev_cnt = None
    for r in daily:
        cnt = int(r.tx_count)
        growth = round(((cnt - prev_cnt) / prev_cnt) * 100.0, 2) if prev_cnt and prev_cnt > 0 else 0.0
        prev_cnt = cnt
        daily_list.append(
            {
                "date": str(r.date),
                "tx_count": cnt,
                "total_value": round(float(r.total_value), 2),
                "avg_ticket": round(float(r.avg_ticket), 2),
                "success_count": int(r.success_count or 0),
                "failed_count": int(r.failed_count or 0),
                "growth_pct": growth,
            }
        )

    # Monthly rollup in Python from daily_list so SQL remains 100% dialect-agnostic
    monthly_map = {}
    for d in daily_list:
        month_key = d["date"][:7]
        m = monthly_map.setdefault(month_key, {"month": month_key, "tx_count": 0, "total_value": 0.0})
        m["tx_count"] += d["tx_count"]
        m["total_value"] = round(m["total_value"] + d["total_value"], 2)

    monthly_list = []
    prev_m_cnt = None
    for m_key in sorted(monthly_map):
        row = monthly_map[m_key]
        row["avg_ticket"] = round(row["total_value"] / row["tx_count"], 2) if row["tx_count"] else 0.0
        row["mom_growth_pct"] = (
            round(((row["tx_count"] - prev_m_cnt) / prev_m_cnt) * 100.0, 2)
            if prev_m_cnt and prev_m_cnt > 0
            else 0.0
        )
        prev_m_cnt = row["tx_count"]
        monthly_list.append(row)

    # Hourly distribution (detect dialect from active session bind)
    bind = db.get_bind()
    kind = bind.dialect.name if bind is not None else "postgresql"
    if kind == "postgresql":
        hour_expr = func.extract("hour", Transaction.tx_timestamp)
    else:
        hour_expr = func.strftime("%H", Transaction.tx_timestamp)

    hourly_rows = db.execute(
        select(
            hour_expr.label("hr"),
            func.count(Transaction.transaction_id).label("tx_count"),
            func.coalesce(func.sum(Transaction.amount), 0).label("total_value"),
            func.sum(case((Transaction.transaction_status == "FAILED", 1), else_=0)).label("failed_count"),
            func.coalesce(func.avg(Transaction.processing_time_ms), 0).label("avg_ms"),
        )
        .group_by(hour_expr)
        .order_by(hour_expr.asc())
    ).all()

    hourly_list = [
        {
            "hour": int(float(r.hr)),
            "tx_count": int(r.tx_count),
            "total_value": round(float(r.total_value), 2),
            "failure_rate_pct": round((int(r.failed_count or 0) / int(r.tx_count)) * 100.0, 2)
            if r.tx_count
            else 0.0,
            "avg_processing_ms": round(float(r.avg_ms), 1),
        }
        for r in hourly_rows
    ]

    # Channel comparison
    channel_rows = db.execute(
        select(
            Transaction.channel,
            func.count(Transaction.transaction_id).label("tx_count"),
            func.coalesce(func.sum(Transaction.amount), 0).label("total_value"),
            func.sum(case((Transaction.transaction_status == "SUCCESS", 1), else_=0)).label("success_count"),
            func.sum(case((Transaction.transaction_status == "FAILED", 1), else_=0)).label("failed_count"),
            func.coalesce(func.avg(Transaction.processing_time_ms), 0).label("avg_ms"),
        )
        .group_by(Transaction.channel)
        .order_by(func.count(Transaction.transaction_id).desc())
    ).all()

    by_channel = [
        {
            "channel": r.channel,
            "tx_count": int(r.tx_count),
            "total_value": round(float(r.total_value), 2),
            "success_rate_pct": round((int(r.success_count or 0) / int(r.tx_count)) * 100.0, 2) if r.tx_count else 0.0,
            "failure_rate_pct": round((int(r.failed_count or 0) / int(r.tx_count)) * 100.0, 2) if r.tx_count else 0.0,
            "avg_processing_ms": round(float(r.avg_ms), 1),
        }
        for r in channel_rows
    ]

    # Category comparison
    cat_rows = db.execute(
        select(
            Merchant.merchant_category,
            func.count(Transaction.transaction_id).label("tx_count"),
            func.coalesce(func.sum(Transaction.amount), 0).label("total_value"),
            func.coalesce(func.avg(Transaction.amount), 0).label("avg_ticket"),
            func.sum(case((Transaction.transaction_status == "FAILED", 1), else_=0)).label("failed_count"),
        )
        .join(Merchant, Transaction.merchant_id == Merchant.merchant_id)
        .group_by(Merchant.merchant_category)
        .order_by(func.sum(Transaction.amount).desc())
    ).all()

    by_category = [
        {
            "category": r.merchant_category,
            "tx_count": int(r.tx_count),
            "total_value": round(float(r.total_value), 2),
            "avg_ticket": round(float(r.avg_ticket), 2),
            "failure_rate_pct": round((int(r.failed_count or 0) / int(r.tx_count)) * 100.0, 2) if r.tx_count else 0.0,
        }
        for r in cat_rows
    ]

    return {
        "daily_trends": daily_list,
        "monthly_trends": monthly_list,
        "hourly_distribution": hourly_list,
        "by_channel": by_channel,
        "by_category": by_category,
    }


@router.get("/customers")
def get_customer_analytics(
    search: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=5, le=200),
    db: Session = Depends(get_db),
):
    """Customer summary metrics, segment breakdown, and top/searchable customers."""
    total_customers = int(db.scalar(select(func.count(Customer.customer_id))) or 0)
    active_customers = int(
        db.scalar(select(func.count(func.distinct(Transaction.customer_id)))) or 0
    )
    avg_spending = float(
        db.scalar(
            select(func.coalesce(func.avg(Transaction.amount), 0)).where(
                Transaction.transaction_status == "SUCCESS"
            )
        )
        or 0
    )

    seg_rows = db.execute(
        select(
            Customer.customer_segment,
            func.count(func.distinct(Customer.customer_id)).label("customers"),
            func.count(Transaction.transaction_id).label("tx_count"),
            func.coalesce(func.sum(Transaction.amount), 0).label("total_spend"),
            func.coalesce(func.avg(Transaction.amount), 0).label("avg_ticket"),
        )
        .join(Transaction, Customer.customer_id == Transaction.customer_id)
        .group_by(Customer.customer_segment)
        .order_by(func.sum(Transaction.amount).desc())
    ).all()

    by_segment = [
        {
            "segment": r.customer_segment,
            "customers": int(r.customers),
            "tx_count": int(r.tx_count),
            "total_spend": round(float(r.total_spend), 2),
            "avg_ticket": round(float(r.avg_ticket), 2),
        }
        for r in seg_rows
    ]

    top_stmt = (
        select(
            Customer.customer_id,
            Customer.full_name,
            Customer.city,
            Customer.customer_segment,
            func.count(Transaction.transaction_id).label("tx_count"),
            func.coalesce(func.sum(Transaction.amount), 0).label("total_spend"),
            func.coalesce(func.avg(Transaction.amount), 0).label("avg_spend"),
            func.coalesce(func.max(TransactionRisk.risk_score), 0).label("max_risk_score"),
        )
        .join(Transaction, Customer.customer_id == Transaction.customer_id)
        .outerjoin(TransactionRisk, Transaction.transaction_id == TransactionRisk.transaction_id)
        .group_by(
            Customer.customer_id,
            Customer.full_name,
            Customer.city,
            Customer.customer_segment,
        )
    )
    if search:
        pat = f"%{search.strip()}%"
        top_stmt = top_stmt.having(
            Customer.customer_id.ilike(pat) | Customer.full_name.ilike(pat) | Customer.city.ilike(pat)
        )

    top_rows = db.execute(
        top_stmt.order_by(func.sum(Transaction.amount).desc()).limit(limit)
    ).all()

    top_customers = [
        {
            "customer_id": r.customer_id,
            "full_name": r.full_name,
            "city": r.city,
            "customer_segment": r.customer_segment,
            "tx_count": int(r.tx_count),
            "total_spend": round(float(r.total_spend), 2),
            "avg_spend": round(float(r.avg_spend), 2),
            "max_risk_score": int(r.max_risk_score or 0),
        }
        for r in top_rows
    ]

    return {
        "summary": {
            "total_customers": total_customers,
            "active_customers": active_customers,
            "avg_transaction_spend": round(avg_spending, 2),
        },
        "by_segment": by_segment,
        "customers": top_customers,
    }


@router.get("/customers/{customer_id}")
def get_customer_history(customer_id: str, limit: int = Query(default=50, ge=1, le=200), db: Session = Depends(get_db)):
    """Return customer profile and recent transaction history."""
    cust = db.get(Customer, customer_id)
    if not cust:
        raise HTTPException(status_code=404, detail=f"Customer {customer_id} not found")

    tx_rows = db.execute(
        select(
            Transaction.transaction_id,
            Transaction.tx_timestamp,
            Transaction.amount,
            Transaction.payment_method,
            Transaction.channel,
            Transaction.location_city,
            Transaction.transaction_status,
            Merchant.merchant_name,
            Merchant.merchant_category,
            func.coalesce(TransactionRisk.risk_score, 0).label("risk_score"),
            func.coalesce(TransactionRisk.risk_level, "LOW").label("risk_level"),
        )
        .join(Merchant, Transaction.merchant_id == Merchant.merchant_id)
        .outerjoin(TransactionRisk, Transaction.transaction_id == TransactionRisk.transaction_id)
        .where(Transaction.customer_id == customer_id)
        .order_by(Transaction.tx_timestamp.desc())
        .limit(limit)
    ).all()

    return {
        "customer": {
            "customer_id": cust.customer_id,
            "full_name": cust.full_name,
            "city": cust.city,
            "state": cust.state,
            "customer_segment": cust.customer_segment,
            "avg_monthly_spend": float(cust.avg_monthly_spend),
        },
        "transactions": [
            {
                "transaction_id": r.transaction_id,
                "tx_timestamp": r.tx_timestamp.isoformat(),
                "amount": float(r.amount),
                "payment_method": r.payment_method,
                "channel": r.channel,
                "location_city": r.location_city,
                "transaction_status": r.transaction_status,
                "merchant_name": r.merchant_name,
                "merchant_category": r.merchant_category,
                "risk_score": int(r.risk_score or 0),
                "risk_level": r.risk_level,
            }
            for r in tx_rows
        ],
    }


@router.get("/merchants")
def get_merchant_analytics(
    category: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=5, le=250),
    db: Session = Depends(get_db),
):
    """Merchant volume, value, avg ticket, success/failure/refund rates, and category summary."""
    cat_rows = db.execute(
        select(
            Merchant.merchant_category,
            func.count(Transaction.transaction_id).label("tx_count"),
            func.coalesce(func.sum(Transaction.amount), 0).label("total_value"),
            func.coalesce(func.avg(Transaction.amount), 0).label("avg_ticket"),
            func.sum(case((Transaction.transaction_status == "SUCCESS", 1), else_=0)).label("success_tx"),
            func.sum(case((Transaction.transaction_status == "FAILED", 1), else_=0)).label("failed_tx"),
            func.sum(case((Transaction.is_refund == True, 1), else_=0)).label("refund_tx"),  # noqa: E712
        )
        .join(Transaction, Merchant.merchant_id == Transaction.merchant_id)
        .group_by(Merchant.merchant_category)
        .order_by(func.sum(Transaction.amount).desc())
    ).all()

    categories = [
        {
            "category": r.merchant_category,
            "tx_count": int(r.tx_count),
            "total_value": round(float(r.total_value), 2),
            "avg_ticket": round(float(r.avg_ticket), 2),
            "success_rate_pct": round((int(r.success_tx or 0) / int(r.tx_count)) * 100.0, 2) if r.tx_count else 0.0,
            "failure_rate_pct": round((int(r.failed_tx or 0) / int(r.tx_count)) * 100.0, 2) if r.tx_count else 0.0,
            "refund_rate_pct": round((int(r.refund_tx or 0) / int(r.tx_count)) * 100.0, 2) if r.tx_count else 0.0,
        }
        for r in cat_rows
    ]

    merch_stmt = (
        select(
            Merchant.merchant_id,
            Merchant.merchant_name,
            Merchant.merchant_category,
            Merchant.city,
            Merchant.risk_tier,
            func.count(Transaction.transaction_id).label("tx_count"),
            func.coalesce(func.sum(Transaction.amount), 0).label("total_value"),
            func.coalesce(func.avg(Transaction.amount), 0).label("avg_ticket"),
            func.sum(case((Transaction.transaction_status == "SUCCESS", 1), else_=0)).label("success_tx"),
            func.sum(case((Transaction.transaction_status == "FAILED", 1), else_=0)).label("failed_tx"),
            func.sum(case((Transaction.is_refund == True, 1), else_=0)).label("refund_tx"),  # noqa: E712
        )
        .join(Transaction, Merchant.merchant_id == Transaction.merchant_id)
        .group_by(
            Merchant.merchant_id,
            Merchant.merchant_name,
            Merchant.merchant_category,
            Merchant.city,
            Merchant.risk_tier,
        )
    )
    if category:
        merch_stmt = merch_stmt.where(Merchant.merchant_category == category.upper())

    merch_rows = db.execute(
        merch_stmt.order_by(func.sum(Transaction.amount).desc()).limit(limit)
    ).all()

    merchants = [
        {
            "merchant_id": r.merchant_id,
            "merchant_name": r.merchant_name,
            "merchant_category": r.merchant_category,
            "city": r.city,
            "risk_tier": r.risk_tier,
            "tx_count": int(r.tx_count),
            "total_value": round(float(r.total_value), 2),
            "avg_ticket": round(float(r.avg_ticket), 2),
            "success_rate_pct": round((int(r.success_tx or 0) / int(r.tx_count)) * 100.0, 2) if r.tx_count else 0.0,
            "failure_rate_pct": round((int(r.failed_tx or 0) / int(r.tx_count)) * 100.0, 2) if r.tx_count else 0.0,
            "refund_rate_pct": round((int(r.refund_tx or 0) / int(r.tx_count)) * 100.0, 2) if r.tx_count else 0.0,
        }
        for r in merch_rows
    ]

    return {"categories": categories, "merchants": merchants}


@router.get("/sql-queries")
def list_sql_catalog():
    """List all documented analytical SQL queries available in sql/*.sql."""
    catalog = load_sql_catalog()
    return {
        "queries": [
            {
                "query_id": spec.query_id,
                "title": spec.title,
                "business_question": spec.business_question,
                "source_file": spec.source_file,
            }
            for spec in catalog.values()
        ]
    }


@router.get("/sql-queries/{query_id}")
def run_sql_catalog_query(query_id: str):
    """Execute one of the PostgreSQL analytical queries from sql/*.sql."""
    engine, kind = get_engine_and_kind()
    if kind != "postgresql":
        raise HTTPException(
            status_code=400,
            detail="Named PostgreSQL analytical SQL execution requires PostgreSQL dialect.",
        )
    try:
        return execute_named_query(engine, query_id.upper())
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
