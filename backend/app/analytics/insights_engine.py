"""
Business Intelligence & Automated Insights Engine.

Derives factual, database-backed analytical observations with explicit
baseline comparisons and clear correlation-vs-causation caveats.
Never fabricates metrics or explanations.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import timedelta
from typing import Any, Dict, List

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.models.entities import Merchant, Transaction, TransactionRisk


@dataclass
class BusinessInsight:
    """Structured analytical insight derived strictly from database records."""

    insight_id: str
    category: str
    severity: str  # INFO | POSITIVE | WARNING
    title: str
    summary: str
    metric_label: str
    metric_value: str
    caveat: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def generate_business_insights(db: Session) -> List[Dict[str, Any]]:
    """
    Compute data-driven operational, payment, merchant, regional, latency,
    and risk insights directly from the active database.
    """
    insights: List[BusinessInsight] = []

    max_ts = db.scalar(select(func.max(Transaction.tx_timestamp)))
    if max_ts is None:
        return [
            BusinessInsight(
                insight_id="NO_DATA",
                category="SYSTEM",
                severity="INFO",
                title="No transaction data loaded yet",
                summary="Load historical transactions or start the live simulator to generate analytical insights.",
                metric_label="Transactions",
                metric_value="0",
                caveat="Observation requires populated transaction records.",
            ).to_dict()
        ]

    # 1. Period-over-Period Volume & Value Change (Last 7d vs Prior 7d)
    recent_start = max_ts - timedelta(days=7)
    prior_start = max_ts - timedelta(days=14)

    recent_row = db.execute(
        select(
            func.count(Transaction.transaction_id),
            func.coalesce(func.sum(Transaction.amount), 0),
        ).where(Transaction.tx_timestamp > recent_start)
    ).one()

    prior_row = db.execute(
        select(
            func.count(Transaction.transaction_id),
            func.coalesce(func.sum(Transaction.amount), 0),
        ).where(
            Transaction.tx_timestamp > prior_start,
            Transaction.tx_timestamp <= recent_start,
        )
    ).one()

    recent_cnt, recent_val = int(recent_row[0] or 0), float(recent_row[1] or 0)
    prior_cnt, prior_val = int(prior_row[0] or 0), float(prior_row[1] or 0)

    if prior_cnt > 0:
        vol_pct = ((recent_cnt - prior_cnt) / prior_cnt) * 100.0
        val_pct = ((recent_val - prior_val) / prior_val) * 100.0 if prior_val > 0 else 0.0
        direction = "increased" if vol_pct >= 0 else "decreased"
        insights.append(
            BusinessInsight(
                insight_id="VOLUME_GROWTH_7D",
                category="TRANSACTION_TRENDS",
                severity="POSITIVE" if vol_pct >= 0 else "WARNING",
                title=f"7-day transaction volume {direction} by {abs(vol_pct):.1f}%",
                summary=(
                    f"Transactions in the latest 7-day window ({recent_cnt:,} tx, "
                    f"INR {recent_val:,.2f}) {direction} by {abs(vol_pct):.1f}% in volume "
                    f"and {val_pct:+.1f}% in value compared with the preceding 7 days "
                    f"({prior_cnt:,} tx, INR {prior_val:,.2f})."
                ),
                metric_label="7D Volume Delta",
                metric_value=f"{vol_pct:+.1f}%",
                caveat="Reflects observed period variance only; does not establish a seasonal or promotional cause.",
            )
        )

    # 2. Payment Method Failure Concentration
    overall_totals = db.execute(
        select(
            func.count(Transaction.transaction_id),
            func.sum(case((Transaction.transaction_status == "FAILED", 1), else_=0)),
        )
    ).one()
    total_all = int(overall_totals[0] or 0)
    failed_all = int(overall_totals[1] or 0)
    overall_fail_rate = (failed_all / total_all * 100.0) if total_all > 0 else 0.0

    method_rows = db.execute(
        select(
            Transaction.payment_method,
            func.count(Transaction.transaction_id).label("cnt"),
            func.sum(case((Transaction.transaction_status == "FAILED", 1), else_=0)).label("failed"),
        )
        .group_by(Transaction.payment_method)
        .having(func.count(Transaction.transaction_id) >= 20)
    ).all()

    if method_rows:
        worst = max(method_rows, key=lambda r: (int(r.failed or 0) / int(r.cnt)))
        worst_rate = (int(worst.failed or 0) / int(worst.cnt)) * 100.0
        share_of_failures = (int(worst.failed or 0) / failed_all * 100.0) if failed_all > 0 else 0.0
        insights.append(
            BusinessInsight(
                insight_id="FAILURE_CONCENTRATION",
                category="OPERATIONAL_RELIABILITY",
                severity="WARNING" if worst_rate > overall_fail_rate * 1.25 else "INFO",
                title=f"Highest failure rate observed in {worst.payment_method} ({worst_rate:.2f}%)",
                summary=(
                    f"{worst.payment_method} recorded {int(worst.failed):,} failed transactions out of "
                    f"{int(worst.cnt):,} ({worst_rate:.2f}% failure rate), compared with the platform "
                    f"average of {overall_fail_rate:.2f}%. It accounts for {share_of_failures:.1f}% of all failures."
                ),
                metric_label=f"{worst.payment_method} Failure Rate",
                metric_value=f"{worst_rate:.2f}%",
                caveat="Higher failure rates correlate with this payment rail; root-cause isolation requires gateway error-code telemetry.",
            )
        )

    # 3. Top Merchant Category Value Contribution
    cat_rows = db.execute(
        select(
            Merchant.merchant_category,
            func.count(Transaction.transaction_id).label("cnt"),
            func.coalesce(func.sum(Transaction.amount), 0).label("val"),
        )
        .join(Merchant, Transaction.merchant_id == Merchant.merchant_id)
        .where(Transaction.transaction_status == "SUCCESS")
        .group_by(Merchant.merchant_category)
        .order_by(func.sum(Transaction.amount).desc())
    ).all()

    if cat_rows:
        total_success_val = sum(float(r.val or 0) for r in cat_rows)
        top_cat = cat_rows[0]
        top_val = float(top_cat.val or 0)
        share_pct = (top_val / total_success_val * 100.0) if total_success_val > 0 else 0.0
        insights.append(
            BusinessInsight(
                insight_id="TOP_MERCHANT_CATEGORY",
                category="MERCHANT_MIX",
                severity="INFO",
                title=f"{top_cat.merchant_category} drives {share_pct:.1f}% of settled transaction value",
                summary=(
                    f"Across {int(top_cat.cnt):,} successful transactions, {top_cat.merchant_category} "
                    f"contributed INR {top_val:,.2f} out of INR {total_success_val:,.2f} total settled value."
                ),
                metric_label="Top Category Share",
                metric_value=f"{share_pct:.1f}%",
                caveat="Value share combines ticket size and frequency; high value does not imply highest transaction count.",
            )
        )

    # 4. Regional Activity Surge (Latest 7d daily rate vs Prior baseline daily rate)
    city_recent = db.execute(
        select(
            Transaction.location_city,
            func.count(Transaction.transaction_id).label("recent_cnt"),
        )
        .where(Transaction.tx_timestamp > recent_start)
        .group_by(Transaction.location_city)
    ).all()
    city_prior = db.execute(
        select(
            Transaction.location_city,
            func.count(Transaction.transaction_id).label("prior_cnt"),
        )
        .where(
            Transaction.tx_timestamp > prior_start,
            Transaction.tx_timestamp <= recent_start,
        )
        .group_by(Transaction.location_city)
    ).all()

    prior_city_map = {r.location_city: int(r.prior_cnt) for r in city_prior}
    city_deltas = []
    for r in city_recent:
        p_cnt = prior_city_map.get(r.location_city, 0)
        if p_cnt >= 20:
            pct = ((int(r.recent_cnt) - p_cnt) / p_cnt) * 100.0
            city_deltas.append((r.location_city, int(r.recent_cnt), p_cnt, pct))

    if city_deltas:
        top_city, c_rec, c_pri, c_pct = max(city_deltas, key=lambda x: x[3])
        insights.append(
            BusinessInsight(
                insight_id="REGIONAL_ACTIVITY_SHIFT",
                category="REGIONAL_ACTIVITY",
                severity="WARNING" if c_pct >= 15.0 else "INFO",
                title=f"{top_city} showed the largest 7-day activity shift ({c_pct:+.1f}%)",
                summary=(
                    f"Transactions originating in {top_city} moved from {c_pri:,} in the prior 7-day "
                    f"window to {c_rec:,} in the latest 7 days ({c_pct:+.1f}%)."
                ),
                metric_label=f"{top_city} 7D Shift",
                metric_value=f"{c_pct:+.1f}%",
                caveat="Geographic shift reflects transaction origin tags and is correlational, not causal.",
            )
        )

    # 5. Processing Time vs Historical Baseline
    recent_24h_start = max_ts - timedelta(hours=24)
    recent_lat = db.scalar(
        select(func.avg(Transaction.processing_time_ms)).where(
            Transaction.tx_timestamp > recent_24h_start
        )
    )
    baseline_lat = db.scalar(
        select(func.avg(Transaction.processing_time_ms)).where(
            Transaction.tx_timestamp <= recent_24h_start
        )
    )

    if recent_lat is not None and baseline_lat is not None and float(baseline_lat) > 0:
        rec_ms = float(recent_lat)
        base_ms = float(baseline_lat)
        lat_diff_pct = ((rec_ms - base_ms) / base_ms) * 100.0
        direction = "higher" if lat_diff_pct >= 0 else "lower"
        insights.append(
            BusinessInsight(
                insight_id="PROCESSING_LATENCY_SHIFT",
                category="SYSTEM_LATENCY",
                severity="WARNING" if lat_diff_pct > 15.0 else "INFO",
                title=f"24-hour processing latency is {abs(lat_diff_pct):.1f}% {direction} than baseline",
                summary=(
                    f"Average processing time in the latest 24 hours was {rec_ms:.1f} ms compared "
                    f"with the historical baseline of {base_ms:.1f} ms."
                ),
                metric_label="24H Avg Latency",
                metric_value=f"{rec_ms:.1f} ms",
                caveat="Latency shifts may coincide with channel mix changes (e.g., more NET_BANKING vs UPI) rather than infrastructure degradation alone.",
            )
        )

    # 6. Risk Alert Concentration (when risk records are populated)
    risk_total = db.scalar(select(func.count(TransactionRisk.risk_id))) or 0
    if risk_total > 0:
        high_crit = db.scalar(
            select(func.count(TransactionRisk.risk_id)).where(
                TransactionRisk.risk_score >= 60
            )
        ) or 0
        high_pct = (int(high_crit) / int(risk_total)) * 100.0
        insights.append(
            BusinessInsight(
                insight_id="RISK_CONCENTRATION",
                category="RISK_INTELLIGENCE",
                severity="WARNING" if high_pct > 5.0 else "INFO",
                title=f"{high_pct:.2f}% of scored transactions fall in High/Critical risk bands",
                summary=(
                    f"{int(high_crit):,} of {int(risk_total):,} scored transactions reached a simulated "
                    f"risk score >= 60 and warrant analyst review."
                ),
                metric_label="Flagged Share (>=60)",
                metric_value=f"{high_pct:.2f}%",
                caveat="High risk scores denote rule-based anomalies for analyst triage, not confirmed fraud.",
            )
        )

    return [ins.to_dict() for ins in insights]
