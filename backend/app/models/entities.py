"""SQLAlchemy 2.0 ORM entities mirroring database/schema.sql."""

from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, List, Optional

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    JSON,
    Numeric,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


BIGINT_PK = BigInteger().with_variant(Integer, "sqlite")
JSON_VARIANT = JSONB().with_variant(JSON(), "sqlite")


class Customer(Base):
    __tablename__ = "customers"
    __table_args__ = (
        CheckConstraint(
            "customer_segment IN ('RETAIL', 'AFFLUENT', 'HNI', 'SME')",
            name="ck_customers_segment",
        ),
        CheckConstraint("avg_monthly_spend >= 0", name="ck_customers_avg_spend"),
    )

    customer_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(160), nullable=False, unique=True)
    phone: Mapped[str] = mapped_column(String(24), nullable=False)
    city: Mapped[str] = mapped_column(String(64), nullable=False)
    state: Mapped[str] = mapped_column(String(64), nullable=False)
    customer_segment: Mapped[str] = mapped_column(String(20), nullable=False)
    avg_monthly_spend: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, default=Decimal("0.00")
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now
    )

    accounts: Mapped[List["Account"]] = relationship(back_populates="customer")


class Account(Base):
    __tablename__ = "accounts"
    __table_args__ = (
        CheckConstraint(
            "account_type IN ('SAVINGS', 'CURRENT', 'SALARY', 'CREDIT_LINE')",
            name="ck_accounts_type",
        ),
        CheckConstraint("currency IN ('INR')", name="ck_accounts_currency"),
        CheckConstraint("current_balance >= 0", name="ck_accounts_balance"),
        CheckConstraint(
            "account_status IN ('ACTIVE', 'FROZEN', 'DORMANT', 'CLOSED')",
            name="ck_accounts_status",
        ),
    )

    account_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    customer_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("customers.customer_id", ondelete="RESTRICT"), nullable=False
    )
    account_number_masked: Mapped[str] = mapped_column(String(32), nullable=False)
    account_type: Mapped[str] = mapped_column(String(20), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="INR")
    current_balance: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, default=Decimal("0.00")
    )
    account_status: Mapped[str] = mapped_column(String(20), nullable=False, default="ACTIVE")
    opened_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now
    )

    customer: Mapped["Customer"] = relationship(back_populates="accounts")


class Merchant(Base):
    __tablename__ = "merchants"
    __table_args__ = (
        CheckConstraint(
            "merchant_category IN ("
            "'GROCERIES', 'ECOMMERCE', 'ELECTRONICS', 'TRAVEL', "
            "'UTILITIES', 'FOOD_DINING', 'HEALTHCARE', "
            "'LUXURY_JEWELRY', 'GAMING_DIGITAL', 'FUEL')",
            name="ck_merchants_category",
        ),
        CheckConstraint("risk_tier IN ('LOW', 'MEDIUM', 'HIGH')", name="ck_merchants_risk_tier"),
    )

    merchant_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    merchant_name: Mapped[str] = mapped_column(String(140), nullable=False)
    merchant_category: Mapped[str] = mapped_column(String(40), nullable=False)
    city: Mapped[str] = mapped_column(String(64), nullable=False)
    risk_tier: Mapped[str] = mapped_column(String(16), nullable=False, default="LOW")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now
    )


class Transaction(Base):
    __tablename__ = "transactions"
    __table_args__ = (
        CheckConstraint("amount > 0", name="ck_transactions_amount"),
        CheckConstraint("currency IN ('INR')", name="ck_transactions_currency"),
        CheckConstraint(
            "payment_method IN ('UPI', 'DEBIT_CARD', 'CREDIT_CARD', "
            "'NET_BANKING', 'IMPS', 'NEFT', 'WALLET')",
            name="ck_transactions_payment_method",
        ),
        CheckConstraint("transaction_type IN ('DEBIT', 'CREDIT')", name="ck_transactions_type"),
        CheckConstraint("channel IN ('MOBILE', 'WEB', 'POS', 'ATM')", name="ck_transactions_channel"),
        CheckConstraint(
            "transaction_status IN ('SUCCESS', 'FAILED', 'PENDING')",
            name="ck_transactions_status",
        ),
        CheckConstraint("processing_time_ms >= 0", name="ck_transactions_processing_ms"),
    )

    transaction_id: Mapped[str] = mapped_column(String(40), primary_key=True)
    customer_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("customers.customer_id", ondelete="RESTRICT"), nullable=False
    )
    account_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("accounts.account_id", ondelete="RESTRICT"), nullable=False
    )
    merchant_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("merchants.merchant_id", ondelete="RESTRICT"), nullable=False
    )
    tx_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="INR")
    payment_method: Mapped[str] = mapped_column(String(24), nullable=False)
    transaction_type: Mapped[str] = mapped_column(String(10), nullable=False)
    location_city: Mapped[str] = mapped_column(String(64), nullable=False)
    device_id: Mapped[str] = mapped_column(String(64), nullable=False)
    channel: Mapped[str] = mapped_column(String(16), nullable=False)
    transaction_status: Mapped[str] = mapped_column(String(16), nullable=False)
    processing_time_ms: Mapped[int] = mapped_column(Integer, nullable=False)
    is_refund: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_simulated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now
    )


class TransactionRisk(Base):
    __tablename__ = "transaction_risk"
    __table_args__ = (
        CheckConstraint("risk_score BETWEEN 0 AND 100", name="ck_risk_score_range"),
        CheckConstraint(
            "risk_level IN ('LOW', 'MEDIUM', 'HIGH', 'CRITICAL')",
            name="ck_risk_level",
        ),
    )

    risk_id: Mapped[int] = mapped_column(BIGINT_PK, primary_key=True, autoincrement=True)
    transaction_id: Mapped[str] = mapped_column(
        String(40),
        ForeignKey("transactions.transaction_id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    risk_score: Mapped[int] = mapped_column(Integer, nullable=False)
    risk_level: Mapped[str] = mapped_column(String(16), nullable=False)
    amount_anomaly_score: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), nullable=False, default=Decimal("0.00")
    )
    velocity_score: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), nullable=False, default=Decimal("0.00")
    )
    location_anomaly_score: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), nullable=False, default=Decimal("0.00")
    )
    new_device_score: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), nullable=False, default=Decimal("0.00")
    )
    merchant_risk_score: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), nullable=False, default=Decimal("0.00")
    )
    triggered_rules: Mapped[Any] = mapped_column(JSON_VARIANT, nullable=False, default=list)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    evaluated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now
    )


class TransactionAlert(Base):
    __tablename__ = "transaction_alerts"
    __table_args__ = (
        CheckConstraint("risk_score BETWEEN 0 AND 100", name="ck_alerts_risk_score"),
        CheckConstraint("severity IN ('HIGH', 'CRITICAL')", name="ck_alerts_severity"),
        CheckConstraint(
            "alert_status IN ('OPEN', 'UNDER_REVIEW', 'ESCALATED', 'RESOLVED', 'FALSE_POSITIVE')",
            name="ck_alerts_status",
        ),
    )

    alert_id: Mapped[str] = mapped_column(String(40), primary_key=True)
    transaction_id: Mapped[str] = mapped_column(
        String(40),
        ForeignKey("transactions.transaction_id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    customer_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("customers.customer_id", ondelete="RESTRICT"), nullable=False
    )
    risk_score: Mapped[int] = mapped_column(Integer, nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False)
    alert_reason: Mapped[str] = mapped_column(Text, nullable=False)
    alert_status: Mapped[str] = mapped_column(String(24), nullable=False, default="OPEN")
    triggered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now
    )


class TransactionInvestigation(Base):
    __tablename__ = "transaction_investigations"
    __table_args__ = (
        CheckConstraint(
            "status IN ('OPEN', 'UNDER_REVIEW', 'ESCALATED', 'RESOLVED', 'FALSE_POSITIVE')",
            name="ck_investigations_status",
        ),
    )

    investigation_id: Mapped[str] = mapped_column(String(40), primary_key=True)
    alert_id: Mapped[str] = mapped_column(
        String(40),
        ForeignKey("transaction_alerts.alert_id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    transaction_id: Mapped[str] = mapped_column(
        String(40),
        ForeignKey("transactions.transaction_id", ondelete="CASCADE"),
        nullable=False,
    )
    assigned_analyst: Mapped[str] = mapped_column(
        String(80), nullable=False, default="Unassigned"
    )
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="OPEN")
    outcome: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    analyst_notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    opened_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    resolved_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now
    )


class InvestigationAuditLog(Base):
    __tablename__ = "investigation_audit_logs"

    audit_id: Mapped[int] = mapped_column(BIGINT_PK, primary_key=True, autoincrement=True)
    investigation_id: Mapped[str] = mapped_column(
        String(40),
        ForeignKey("transaction_investigations.investigation_id", ondelete="CASCADE"),
        nullable=False,
    )
    changed_by: Mapped[str] = mapped_column(String(80), nullable=False)
    previous_status: Mapped[Optional[str]] = mapped_column(String(24), nullable=True)
    new_status: Mapped[str] = mapped_column(String(24), nullable=False)
    action_type: Mapped[str] = mapped_column(String(32), nullable=False)
    note_snapshot: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    changed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )


class DataQualityLog(Base):
    __tablename__ = "data_quality_logs"

    quality_log_id: Mapped[int] = mapped_column(BIGINT_PK, primary_key=True, autoincrement=True)
    batch_id: Mapped[str] = mapped_column(String(64), nullable=False)
    raw_transaction_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    failure_category: Mapped[str] = mapped_column(String(48), nullable=False)
    failure_reason: Mapped[str] = mapped_column(Text, nullable=False)
    raw_payload: Mapped[Optional[Any]] = mapped_column(JSON_VARIANT, nullable=True)
    logged_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
