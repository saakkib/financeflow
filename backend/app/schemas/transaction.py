"""Pydantic v2 schemas for transaction validation, risk scoring, and quality reports."""

from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field, field_validator


PaymentMethod = Literal[
    "UPI", "DEBIT_CARD", "CREDIT_CARD", "NET_BANKING", "IMPS", "NEFT", "WALLET"
]
TransactionType = Literal["DEBIT", "CREDIT"]
ChannelType = Literal["MOBILE", "WEB", "POS", "ATM"]
TransactionStatus = Literal["SUCCESS", "FAILED", "PENDING"]


class TransactionRecordSchema(BaseModel):
    """Strict validation schema for incoming financial transactions."""

    transaction_id: str = Field(..., min_length=4, max_length=40)
    customer_id: str = Field(..., min_length=4, max_length=32)
    account_id: str = Field(..., min_length=4, max_length=32)
    merchant_id: str = Field(..., min_length=4, max_length=32)
    tx_timestamp: datetime
    amount: Decimal = Field(..., gt=Decimal("0"), max_digits=14, decimal_places=2)
    currency: Literal["INR"] = "INR"
    payment_method: PaymentMethod
    transaction_type: TransactionType
    location_city: str = Field(..., min_length=2, max_length=64)
    device_id: str = Field(..., min_length=4, max_length=64)
    channel: ChannelType
    transaction_status: TransactionStatus
    processing_time_ms: int = Field(..., ge=0, le=120000)
    is_refund: bool = False
    is_simulated: bool = True

    @field_validator("location_city", "device_id", "transaction_id")
    @classmethod
    def strip_non_empty(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field cannot be blank")
        return cleaned


class ValidationFailureRecord(BaseModel):
    """Represents a quarantined transaction record that failed data quality checks."""

    batch_id: str
    raw_transaction_id: Optional[str] = None
    failure_category: str
    failure_reason: str
    raw_payload: Optional[Dict[str, Any]] = None


class DataQualityReport(BaseModel):
    """Summary report emitted by the validation pipeline."""

    batch_id: str
    total_received: int
    valid_count: int
    invalid_count: int
    duplicate_count: int
    missing_field_count: int
    invalid_amount_count: int
    invalid_timestamp_count: int
    referential_failure_count: int
    validation_pass_rate: float
    failures_sample: List[ValidationFailureRecord] = Field(default_factory=list)
