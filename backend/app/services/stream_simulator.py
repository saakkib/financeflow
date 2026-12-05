"""
Real-Time Transaction Streaming Simulator.

Generates live synthetic banking transactions at a configurable interval and
batch size, validates them, scores risk, persists to PostgreSQL/SQLite, and
broadcasts enriched events to connected WebSocket clients.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Any, Dict, Optional

import pandas as pd
from sqlalchemy import select

from app.config.logging_config import get_logger
from app.config.settings import get_settings
from app.database.session import get_session_factory
from app.models.entities import Account, Customer, Merchant, Transaction
from app.risk_engine.scorer import score_and_persist_single_transaction
from app.services.data_generator import SyntheticBankingDataGenerator
from app.services.data_validator import TransactionDataValidator, persist_quality_failures
from app.websocket.manager import ws_manager

logger = get_logger("stream_simulator")


class LiveStreamSimulator:
    """Lifecycle-managed async simulator with Start / Pause / Stop controls."""

    def __init__(self) -> None:
        settings = get_settings()
        self.status: str = "STOPPED"  # RUNNING | PAUSED | STOPPED
        self.interval_ms: int = settings.stream_interval_ms
        self.batch_size: int = settings.stream_batch_size
        self.total_live_processed: int = 0
        self.total_live_alerts: int = 0
        self.last_batch_at: Optional[str] = None
        self.last_error: Optional[str] = None
        self._task: Optional[asyncio.Task] = None
        self._generator = SyntheticBankingDataGenerator(seed=settings.generator_seed + 1000)

        # Cached entity reference DataFrames for fast live generation
        self._customers_df: Optional[pd.DataFrame] = None
        self._accounts_df: Optional[pd.DataFrame] = None
        self._merchants_df: Optional[pd.DataFrame] = None
        self._merchant_name_map: Dict[str, str] = {}
        self._merchant_cat_map: Dict[str, str] = {}
        self._customer_name_map: Dict[str, str] = {}
        self._validator: Optional[TransactionDataValidator] = None

    def _ensure_reference_cache(self) -> bool:
        """Load customers, accounts, and merchants from DB into memory cache."""
        if self._customers_df is not None and not self._customers_df.empty:
            return True

        SessionLocal = get_session_factory()
        with SessionLocal() as db:
            customers = db.execute(
                select(
                    Customer.customer_id,
                    Customer.full_name,
                    Customer.city,
                    Customer.customer_segment,
                )
            ).all()
            accounts = db.execute(
                select(Account.account_id, Account.customer_id)
            ).all()
            merchants = db.execute(
                select(
                    Merchant.merchant_id,
                    Merchant.merchant_name,
                    Merchant.merchant_category,
                    Merchant.risk_tier,
                )
            ).all()

        if not customers or not accounts or not merchants:
            return False

        self._customers_df = pd.DataFrame(
            customers, columns=["customer_id", "full_name", "city", "customer_segment"]
        )
        self._accounts_df = pd.DataFrame(accounts, columns=["account_id", "customer_id"])
        self._merchants_df = pd.DataFrame(
            merchants, columns=["merchant_id", "merchant_name", "merchant_category", "risk_tier"]
        )

        self._customer_name_map = dict(
            zip(self._customers_df["customer_id"], self._customers_df["full_name"])
        )
        self._merchant_name_map = dict(
            zip(self._merchants_df["merchant_id"], self._merchants_df["merchant_name"])
        )
        self._merchant_cat_map = dict(
            zip(self._merchants_df["merchant_id"], self._merchants_df["merchant_category"])
        )

        self._validator = TransactionDataValidator(
            valid_customers=set(self._customers_df["customer_id"]),
            account_to_customer=dict(
                zip(self._accounts_df["account_id"], self._accounts_df["customer_id"])
            ),
            valid_merchants=set(self._merchants_df["merchant_id"]),
        )
        return True

    def invalidate_cache(self) -> None:
        self._customers_df = None
        self._accounts_df = None
        self._merchants_df = None
        self._validator = None

    async def start(self) -> dict:
        if self.status == "RUNNING":
            return self.get_state()
        self.status = "RUNNING"
        self.last_error = None
        if self._task is None or self._task.done():
            self._task = asyncio.create_task(self._run_loop())
        logger.info("Live stream simulator started (interval=%dms, batch=%d)", self.interval_ms, self.batch_size)
        return self.get_state()

    async def pause(self) -> dict:
        if self.status == "RUNNING":
            self.status = "PAUSED"
            logger.info("Live stream simulator paused")
        return self.get_state()

    async def stop(self) -> dict:
        self.status = "STOPPED"
        if self._task and not self._task.done():
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        self._task = None
        logger.info("Live stream simulator stopped")
        return self.get_state()

    def update_config(self, interval_ms: Optional[int] = None, batch_size: Optional[int] = None) -> dict:
        if interval_ms is not None:
            self.interval_ms = max(250, min(10000, interval_ms))
        if batch_size is not None:
            self.batch_size = max(1, min(10, batch_size))
        return self.get_state()

    def get_state(self) -> Dict[str, Any]:
        return {
            "status": self.status,
            "interval_ms": self.interval_ms,
            "batch_size": self.batch_size,
            "total_live_processed": self.total_live_processed,
            "total_live_alerts": self.total_live_alerts,
            "last_batch_at": self.last_batch_at,
            "last_error": self.last_error,
            "is_simulated": True,
        }

    def process_single_live_batch(self) -> list[dict]:
        """Synchronously generate, validate, store, and score one live batch."""
        if not self._ensure_reference_cache():
            raise RuntimeError("No customers/accounts/merchants in database to simulate live transactions.")

        assert self._customers_df is not None
        assert self._accounts_df is not None
        assert self._merchants_df is not None
        assert self._validator is not None

        raw_df = self._generator.generate_transactions(
            customers_df=self._customers_df,
            accounts_df=self._accounts_df,
            merchants_df=self._merchants_df,
            count=self.batch_size,
            is_live=True,
        )
        clean_df, failures, _ = self._validator.validate_dataframe(raw_df)

        SessionLocal = get_session_factory()
        emitted: list[dict] = []
        with SessionLocal() as db:
            if failures:
                persist_quality_failures(db, failures)

            for row in clean_df.to_dict(orient="records"):
                tx = Transaction(**row)
                db.add(tx)
                db.commit()
                db.refresh(tx)

                risk_res = score_and_persist_single_transaction(db, tx)
                self.total_live_processed += 1
                if risk_res.risk_score >= get_settings().risk_threshold_high:
                    self.total_live_alerts += 1

                emitted.append(
                    {
                        "transaction_id": tx.transaction_id,
                        "customer_id": tx.customer_id,
                        "customer_name": self._customer_name_map.get(tx.customer_id, tx.customer_id),
                        "account_id": tx.account_id,
                        "merchant_id": tx.merchant_id,
                        "merchant_name": self._merchant_name_map.get(tx.merchant_id, tx.merchant_id),
                        "merchant_category": self._merchant_cat_map.get(tx.merchant_id, "OTHER"),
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
                        "risk_score": risk_res.risk_score,
                        "risk_level": risk_res.risk_level,
                        "triggered_rules": risk_res.triggered_rules,
                        "explanation": risk_res.explanation,
                    }
                )

        self.last_batch_at = datetime.now(timezone.utc).isoformat()
        return emitted

    async def _run_loop(self) -> None:
        while self.status in ("RUNNING", "PAUSED"):
            if self.status == "PAUSED":
                await asyncio.sleep(0.3)
                continue

            try:
                events = await asyncio.to_thread(self.process_single_live_batch)
                if events:
                    await ws_manager.broadcast_json(
                        {
                            "type": "transactions_batch",
                            "is_simulated": True,
                            "timestamp": datetime.now(timezone.utc).isoformat(),
                            "transactions": events,
                            "simulator": self.get_state(),
                        }
                    )
                self.last_error = None
            except Exception as exc:
                self.last_error = str(exc)
                logger.error("Error in live simulation loop: %s", exc)

            await asyncio.sleep(self.interval_ms / 1000.0)


stream_simulator = LiveStreamSimulator()
