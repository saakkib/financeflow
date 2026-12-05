"""
Explainable Rule-Based Transaction Risk Engine.

Evaluates 5 transparent indicators to produce a 0-100 simulated risk score:
  A. Amount Anomaly (0-30 pts)
  B. Transaction Velocity (0-25 pts)
  C. Location Anomaly (0-20 pts)
  D. New Device (0-15 pts)
  E. Merchant Risk (0-10 pts)

Distinguishes clearly between an anomaly/alert and confirmed fraud.
"""

from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import time
from typing import Any, Deque, Dict, List, Set, Tuple
import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config.logging_config import get_logger
from app.config.settings import get_settings
from app.models.entities import (
    InvestigationAuditLog,
    Merchant,
    Transaction,
    TransactionAlert,
    TransactionInvestigation,
    TransactionRisk,
)

logger = get_logger("risk_engine")


@dataclass
class RiskEvaluationResult:
    """Detailed explainable risk score output for a single transaction."""

    transaction_id: str
    risk_score: int
    risk_level: str
    amount_anomaly_score: float
    velocity_score: float
    location_anomaly_score: float
    new_device_score: float
    merchant_risk_score: float
    triggered_rules: List[str]
    explanation: str


def classify_risk_level(score: int) -> str:
    """Map numeric 0-100 score onto configured simulated risk thresholds."""
    settings = get_settings()
    if score >= settings.risk_threshold_critical:
        return "CRITICAL"
    if score >= settings.risk_threshold_high:
        return "HIGH"
    if score >= settings.risk_threshold_medium:
        return "MEDIUM"
    return "LOW"


def evaluate_transaction_rules(
    *,
    transaction_id: str,
    amount: float,
    tx_timestamp: datetime,
    location_city: str,
    device_id: str,
    merchant_category: str,
    merchant_risk_tier: str,
    historical_avg_amount: float,
    historical_tx_count: int,
    recent_window_count: int,
    known_cities: Set[str],
    known_devices: Set[str],
) -> RiskEvaluationResult:
    """
    Score a single transaction against 5 explainable rules and generate an
    analyst-ready narrative explanation.
    """
    settings = get_settings()
    triggered: List[str] = []
    reasons: List[str] = []

    # A. Amount Anomaly (0 - 30)
    amt_score = 0.0
    baseline_avg = historical_avg_amount if historical_tx_count >= 3 and historical_avg_amount > 0 else 2500.0
    ratio = amount / baseline_avg
    if ratio >= settings.amount_anomaly_multiplier * 2.0:
        amt_score = 30.0
        triggered.append("AMOUNT_SPIKE_EXTREME")
        reasons.append(
            f"Amount INR {amount:,.2f} is {ratio:.1f}x the customer's historical mean (INR {baseline_avg:,.2f})."
        )
    elif ratio >= settings.amount_anomaly_multiplier:
        amt_score = 22.0
        triggered.append("AMOUNT_SPIKE_HIGH")
        reasons.append(
            f"Amount INR {amount:,.2f} exceeds {settings.amount_anomaly_multiplier:.1f}x customer average (INR {baseline_avg:,.2f})."
        )
    elif ratio >= 2.0 and amount >= 10000:
        amt_score = 12.0
        triggered.append("AMOUNT_ELEVATED")
        reasons.append(
            f"Amount INR {amount:,.2f} is {ratio:.1f}x customer average (INR {baseline_avg:,.2f})."
        )

    # B. Transaction Velocity (0 - 25)
    vel_score = 0.0
    if recent_window_count >= settings.velocity_max_tx_count + 1:
        vel_score = 25.0
        triggered.append("VELOCITY_BURST_SEVERE")
        reasons.append(
            f"{recent_window_count} transactions recorded within {settings.velocity_window_minutes} minutes."
        )
    elif recent_window_count >= settings.velocity_max_tx_count - 1:
        vel_score = 16.0
        triggered.append("VELOCITY_BURST_ELEVATED")
        reasons.append(
            f"Elevated burst of {recent_window_count} transactions within {settings.velocity_window_minutes} minutes."
        )

    # C. Location Anomaly (0 - 20)
    loc_score = 0.0
    if known_cities and location_city not in known_cities:
        loc_score = 20.0
        triggered.append("UNUSUAL_LOCATION")
        reasons.append(
            f"Transaction originated in {location_city}, outside customer's established cities ({', '.join(sorted(known_cities)[:3])})."
        )

    # D. New Device (0 - 15)
    dev_score = 0.0
    if known_devices and device_id not in known_devices:
        dev_score = 15.0
        triggered.append("NEW_DEVICE_DETECTED")
        reasons.append(
            f"Unrecognized device {device_id} (customer previously used {len(known_devices)} known device(s))."
        )

    # E. Merchant Risk (0 - 10)
    merch_score = 0.0
    if merchant_risk_tier == "HIGH":
        merch_score = 10.0
        triggered.append("HIGH_RISK_MERCHANT_CATEGORY")
        reasons.append(f"Merchant category {merchant_category} carries an elevated baseline risk tier.")
    elif merchant_risk_tier == "MEDIUM":
        merch_score = 4.0

    total_score = int(min(100, round(amt_score + vel_score + loc_score + dev_score + merch_score)))
    risk_level = classify_risk_level(total_score)

    if reasons:
        explanation = (
            f"[{risk_level} | Score {total_score}/100] "
            + " ".join(reasons)
            + " Note: Simulated analytical anomaly for analyst triage; not a fraud determination."
        )
    else:
        explanation = (
            f"[{risk_level} | Score {total_score}/100] Activity aligns with customer's "
            f"historical spending baseline (avg INR {baseline_avg:,.2f}), known city, and known device."
        )

    return RiskEvaluationResult(
        transaction_id=transaction_id,
        risk_score=total_score,
        risk_level=risk_level,
        amount_anomaly_score=amt_score,
        velocity_score=vel_score,
        location_anomaly_score=loc_score,
        new_device_score=dev_score,
        merchant_risk_score=merch_score,
        triggered_rules=triggered,
        explanation=explanation,
    )


def score_unscored_transactions(db: Session, batch_size: int = 5000) -> Dict[str, Any]:
    """
    Score all transactions that do not yet have a transaction_risk row.
    Processes transactions chronologically so customer baselines (avg spend,
    known cities, known devices, 15-min velocity windows) evolve accurately
    without look-ahead leakage.
    """
    t0 = time.perf_counter()
    settings = get_settings()

    scored_ids_subq = select(TransactionRisk.transaction_id)
    unscored_rows = db.execute(
        select(
            Transaction.transaction_id,
            Transaction.customer_id,
            Transaction.tx_timestamp,
            Transaction.amount,
            Transaction.location_city,
            Transaction.device_id,
            Merchant.merchant_category,
            Merchant.risk_tier,
        )
        .join(Merchant, Transaction.merchant_id == Merchant.merchant_id)
        .where(~Transaction.transaction_id.in_(scored_ids_subq))
        .order_by(Transaction.tx_timestamp.asc())
    ).all()

    if not unscored_rows:
        return {"scored": 0, "alerts_created": 0, "elapsed_seconds": 0.0}

    # Seed running customer history from any already-scored transactions
    cust_sum: Dict[str, float] = defaultdict(float)
    cust_cnt: Dict[str, int] = defaultdict(int)
    cust_cities: Dict[str, Set[str]] = defaultdict(set)
    cust_devices: Dict[str, Set[str]] = defaultdict(set)
    cust_window: Dict[str, Deque[datetime]] = defaultdict(deque)

    existing_agg = db.execute(
        select(
            Transaction.customer_id,
            func.sum(Transaction.amount),
            func.count(Transaction.transaction_id),
        )
        .join(TransactionRisk, Transaction.transaction_id == TransactionRisk.transaction_id)
        .group_by(Transaction.customer_id)
    ).all()
    for cid, total_amt, cnt in existing_agg:
        cust_sum[cid] = float(total_amt or 0)
        cust_cnt[cid] = int(cnt or 0)

    if existing_agg:
        prior_meta = db.execute(
            select(
                Transaction.customer_id,
                Transaction.location_city,
                Transaction.device_id,
            )
            .join(TransactionRisk, Transaction.transaction_id == TransactionRisk.transaction_id)
            .distinct()
        ).all()
        for cid, city, dev in prior_meta:
            cust_cities[cid].add(city)
            cust_devices[cid].add(dev)

    window_delta = timedelta(minutes=settings.velocity_window_minutes)
    risk_mappings: List[dict] = []
    alert_mappings: List[dict] = []
    inv_mappings: List[dict] = []
    audit_mappings: List[dict] = []
    now = datetime.now(timezone.utc)

    for row in unscored_rows:
        tx_id, cid, ts, amt_dec, city, dev, m_cat, m_tier = row
        amt = float(amt_dec)
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)

        win = cust_window[cid]
        while win and (ts - win[0]) > window_delta:
            win.popleft()
        recent_count = len(win) + 1

        avg_amt = (cust_sum[cid] / cust_cnt[cid]) if cust_cnt[cid] > 0 else 0.0
        result = evaluate_transaction_rules(
            transaction_id=tx_id,
            amount=amt,
            tx_timestamp=ts,
            location_city=city,
            device_id=dev,
            merchant_category=m_cat,
            merchant_risk_tier=m_tier,
            historical_avg_amount=avg_amt,
            historical_tx_count=cust_cnt[cid],
            recent_window_count=recent_count,
            known_cities=cust_cities[cid],
            known_devices=cust_devices[cid],
        )

        # Update running customer baseline AFTER evaluating current tx
        cust_sum[cid] += amt
        cust_cnt[cid] += 1
        cust_cities[cid].add(city)
        cust_devices[cid].add(dev)
        win.append(ts)

        risk_mappings.append(
            {
                "transaction_id": result.transaction_id,
                "risk_score": result.risk_score,
                "risk_level": result.risk_level,
                "amount_anomaly_score": Decimal(str(result.amount_anomaly_score)),
                "velocity_score": Decimal(str(result.velocity_score)),
                "location_anomaly_score": Decimal(str(result.location_anomaly_score)),
                "new_device_score": Decimal(str(result.new_device_score)),
                "merchant_risk_score": Decimal(str(result.merchant_risk_score)),
                "triggered_rules": result.triggered_rules,
                "explanation": result.explanation,
                "evaluated_at": now,
            }
        )

        if result.risk_score >= settings.risk_threshold_high:
            alert_id = f"ALT_{uuid.uuid4().hex[:14].upper()}"
            inv_id = f"INV_{uuid.uuid4().hex[:14].upper()}"
            severity = "CRITICAL" if result.risk_score >= settings.risk_threshold_critical else "HIGH"
            alert_mappings.append(
                {
                    "alert_id": alert_id,
                    "transaction_id": tx_id,
                    "customer_id": cid,
                    "risk_score": result.risk_score,
                    "severity": severity,
                    "alert_reason": result.explanation,
                    "alert_status": "OPEN",
                    "triggered_at": ts,
                }
            )
            inv_mappings.append(
                {
                    "investigation_id": inv_id,
                    "alert_id": alert_id,
                    "transaction_id": tx_id,
                    "assigned_analyst": "Unassigned",
                    "status": "OPEN",
                    "outcome": None,
                    "analyst_notes": "",
                    "opened_at": ts,
                }
            )
            audit_mappings.append(
                {
                    "investigation_id": inv_id,
                    "changed_by": "RiskEngine",
                    "previous_status": None,
                    "new_status": "OPEN",
                    "action_type": "ALERT_CREATED",
                    "note_snapshot": f"Auto-opened from {severity} risk score ({result.risk_score}/100).",
                    "changed_at": now,
                }
            )

    for start in range(0, len(risk_mappings), batch_size):
        db.bulk_insert_mappings(TransactionRisk, risk_mappings[start : start + batch_size])
        db.commit()

    for start in range(0, len(alert_mappings), batch_size):
        db.bulk_insert_mappings(TransactionAlert, alert_mappings[start : start + batch_size])
        db.commit()

    for start in range(0, len(inv_mappings), batch_size):
        db.bulk_insert_mappings(TransactionInvestigation, inv_mappings[start : start + batch_size])
        db.commit()

    for start in range(0, len(audit_mappings), batch_size):
        db.bulk_insert_mappings(InvestigationAuditLog, audit_mappings[start : start + batch_size])
        db.commit()

    elapsed = round(time.perf_counter() - t0, 2)
    logger.info(
        "Scored %d transactions (%d alerts opened) in %.2fs",
        len(risk_mappings),
        len(alert_mappings),
        elapsed,
    )
    return {
        "scored": len(risk_mappings),
        "alerts_created": len(alert_mappings),
        "elapsed_seconds": elapsed,
    }


def score_and_persist_single_transaction(db: Session, tx: Transaction) -> RiskEvaluationResult:
    """Score a newly ingested live transaction against DB history and persist risk + alert if triggered."""
    settings = get_settings()
    merchant = db.get(Merchant, tx.merchant_id)
    m_cat = merchant.merchant_category if merchant else "ECOMMERCE"
    m_tier = merchant.risk_tier if merchant else "LOW"

    stats = db.execute(
        select(
            func.coalesce(func.avg(Transaction.amount), 0),
            func.count(Transaction.transaction_id),
        ).where(
            Transaction.customer_id == tx.customer_id,
            Transaction.transaction_id != tx.transaction_id,
        )
    ).one()
    hist_avg = float(stats[0] or 0)
    hist_cnt = int(stats[1] or 0)

    tx_ts = tx.tx_timestamp if tx.tx_timestamp.tzinfo else tx.tx_timestamp.replace(tzinfo=timezone.utc)
    win_start = tx_ts - timedelta(minutes=settings.velocity_window_minutes)
    recent_cnt = (
        db.scalar(
            select(func.count(Transaction.transaction_id)).where(
                Transaction.customer_id == tx.customer_id,
                Transaction.tx_timestamp >= win_start,
                Transaction.tx_timestamp <= tx_ts,
            )
        )
        or 1
    )

    hist_cities = set(
        db.scalars(
            select(Transaction.location_city)
            .where(
                Transaction.customer_id == tx.customer_id,
                Transaction.transaction_id != tx.transaction_id,
            )
            .distinct()
        ).all()
    )
    hist_devices = set(
        db.scalars(
            select(Transaction.device_id)
            .where(
                Transaction.customer_id == tx.customer_id,
                Transaction.transaction_id != tx.transaction_id,
            )
            .distinct()
        ).all()
    )

    result = evaluate_transaction_rules(
        transaction_id=tx.transaction_id,
        amount=float(tx.amount),
        tx_timestamp=tx_ts,
        location_city=tx.location_city,
        device_id=tx.device_id,
        merchant_category=m_cat,
        merchant_risk_tier=m_tier,
        historical_avg_amount=hist_avg,
        historical_tx_count=hist_cnt,
        recent_window_count=int(recent_cnt),
        known_cities=hist_cities,
        known_devices=hist_devices,
    )

    risk_row = TransactionRisk(
        transaction_id=result.transaction_id,
        risk_score=result.risk_score,
        risk_level=result.risk_level,
        amount_anomaly_score=Decimal(str(result.amount_anomaly_score)),
        velocity_score=Decimal(str(result.velocity_score)),
        location_anomaly_score=Decimal(str(result.location_anomaly_score)),
        new_device_score=Decimal(str(result.new_device_score)),
        merchant_risk_score=Decimal(str(result.merchant_risk_score)),
        triggered_rules=result.triggered_rules,
        explanation=result.explanation,
    )
    db.add(risk_row)

    if result.risk_score >= settings.risk_threshold_high:
        alert_id = f"ALT_{uuid.uuid4().hex[:14].upper()}"
        inv_id = f"INV_{uuid.uuid4().hex[:14].upper()}"
        severity = "CRITICAL" if result.risk_score >= settings.risk_threshold_critical else "HIGH"
        db.add(
            TransactionAlert(
                alert_id=alert_id,
                transaction_id=tx.transaction_id,
                customer_id=tx.customer_id,
                risk_score=result.risk_score,
                severity=severity,
                alert_reason=result.explanation,
                alert_status="OPEN",
                triggered_at=tx_ts,
            )
        )
        db.add(
            TransactionInvestigation(
                investigation_id=inv_id,
                alert_id=alert_id,
                transaction_id=tx.transaction_id,
                assigned_analyst="Unassigned",
                status="OPEN",
                analyst_notes="",
                opened_at=tx_ts,
            )
        )
        db.add(
            InvestigationAuditLog(
                investigation_id=inv_id,
                changed_by="RiskEngine",
                previous_status=None,
                new_status="OPEN",
                action_type="ALERT_CREATED",
                note_snapshot=f"Auto-opened from live {severity} score ({result.risk_score}/100).",
            )
        )

    db.commit()
    return result
