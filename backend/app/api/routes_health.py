"""System Health & Data Quality telemetry endpoint."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database.session import check_database_health, get_db
from app.models.entities import DataQualityLog, Transaction, TransactionAlert, TransactionRisk
from app.services.stream_simulator import stream_simulator
from app.websocket.manager import ws_manager

router = APIRouter(prefix="/api/v1", tags=["System Health"])


@router.get("/health")
def get_system_health(db: Session = Depends(get_db)):
    """Report live API, database, WebSocket, simulator, and data quality status."""
    db_health = check_database_health()
    total_transactions = int(db.scalar(select(func.count(Transaction.transaction_id))) or 0)
    total_scored = int(db.scalar(select(func.count(TransactionRisk.risk_id))) or 0)
    total_alerts = int(db.scalar(select(func.count(TransactionAlert.alert_id))) or 0)
    dq_failures_count = int(db.scalar(select(func.count(DataQualityLog.quality_log_id))) or 0)

    recent_dq_rows = db.scalars(
        select(DataQualityLog).order_by(DataQualityLog.logged_at.desc()).limit(15)
    ).all()

    return {
        "api_status": "HEALTHY",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "database": db_health,
        "websocket": {
            "status": "ACTIVE",
            "active_connections": ws_manager.active_count,
        },
        "simulator": stream_simulator.get_state(),
        "records": {
            "total_transactions": total_transactions,
            "total_risk_scored": total_scored,
            "total_alerts": total_alerts,
            "data_quality_failures": dq_failures_count,
        },
        "recent_validation_failures": [
            {
                "quality_log_id": r.quality_log_id,
                "batch_id": r.batch_id,
                "raw_transaction_id": r.raw_transaction_id,
                "failure_category": r.failure_category,
                "failure_reason": r.failure_reason,
                "logged_at": r.logged_at.isoformat(),
            }
            for r in recent_dq_rows
        ],
    }
