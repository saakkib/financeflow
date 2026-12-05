"""Phase 4 tests: Risk Engine, FastAPI REST endpoints, Investigations audit trail, and WebSocket."""

from datetime import datetime, timezone
from pathlib import Path
import sys

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.database import session as db_session
from app.database.session import Base, get_db
from app.main import app
from app.models.entities import Account, Customer, Merchant, Transaction
from app.risk_engine.scorer import evaluate_transaction_rules, score_unscored_transactions
from app.services.data_generator import SyntheticBankingDataGenerator


def test_risk_rule_engine_scores_multi_indicator_anomaly_as_critical():
    res = evaluate_transaction_rules(
        transaction_id="TXN_RISK_001",
        amount=45000.0,
        tx_timestamp=datetime.now(timezone.utc),
        location_city="Delhi",
        device_id="DEV_UNKNOWN_999",
        merchant_category="LUXURY_JEWELRY",
        merchant_risk_tier="HIGH",
        historical_avg_amount=2000.0,
        historical_tx_count=20,
        recent_window_count=5,
        known_cities={"Mumbai"},
        known_devices={"DEV_001"},
    )
    assert res.risk_score >= 80
    assert res.risk_level == "CRITICAL"
    assert "AMOUNT_SPIKE_EXTREME" in res.triggered_rules
    assert "VELOCITY_BURST_SEVERE" in res.triggered_rules
    assert "UNUSUAL_LOCATION" in res.triggered_rules
    assert "NEW_DEVICE_DETECTED" in res.triggered_rules
    assert "not a fraud determination" in res.explanation.lower()


@pytest.fixture()
def api_client(tmp_path):
    db_file = tmp_path / "test_api.db"
    engine = create_engine(
        f"sqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False},
        future=True,
    )
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    gen = SyntheticBankingDataGenerator(seed=55)
    ds = gen.generate_full_dataset(customer_count=40, merchant_count=20, transaction_count=400)

    # Guarantee at least one high-risk alert & investigation in the 400-row fixture
    sample_cust = ds.customers.iloc[0]
    sample_acc = ds.accounts[ds.accounts["customer_id"] == sample_cust["customer_id"]].iloc[0]
    sample_merch = ds.merchants.iloc[0]
    alt_city = "Chennai" if sample_cust["city"] != "Chennai" else "Kolkata"
    alert_tx = {
        "transaction_id": "TXN_FIXTURE_HIGH_001",
        "customer_id": sample_cust["customer_id"],
        "account_id": sample_acc["account_id"],
        "merchant_id": sample_merch["merchant_id"],
        "tx_timestamp": datetime.now(timezone.utc),
        "amount": 250000.00,
        "currency": "INR",
        "payment_method": "CREDIT_CARD",
        "transaction_type": "DEBIT",
        "location_city": alt_city,
        "device_id": "DEV_ANOMALY_TEST",
        "channel": "WEB",
        "transaction_status": "SUCCESS",
        "processing_time_ms": 320,
        "is_refund": False,
        "is_simulated": True,
    }

    with TestingSession() as db:
        db.bulk_insert_mappings(Customer, ds.customers.to_dict(orient="records"))
        db.bulk_insert_mappings(Account, ds.accounts.to_dict(orient="records"))
        db.bulk_insert_mappings(Merchant, ds.merchants.to_dict(orient="records"))
        db.bulk_insert_mappings(Transaction, ds.transactions.to_dict(orient="records") + [alert_tx])
        db.commit()
        score_unscored_transactions(db)

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    prev_engine = db_session._engine
    prev_kind = db_session._backend_kind
    prev_session = db_session._SessionLocal
    db_session._engine = engine
    db_session._backend_kind = "sqlite"
    db_session._SessionLocal = TestingSession

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield client, ds
    app.dependency_overrides.clear()
    db_session._engine = prev_engine
    db_session._backend_kind = prev_kind
    db_session._SessionLocal = prev_session


def test_overview_analytics_and_transactions_endpoints(api_client):
    client, _ = api_client

    ov = client.get("/api/v1/overview")
    assert ov.status_code == 200
    ov_data = ov.json()
    assert ov_data["kpis"]["total_transactions"] == 401
    assert ov_data["kpis"]["total_transaction_value"] > 0

    tx_list = client.get("/api/v1/transactions?page=1&page_size=10")
    assert tx_list.status_code == 200
    tx_json = tx_list.json()
    assert len(tx_json["items"]) == 10
    first_tx_id = tx_json["items"][0]["transaction_id"]

    tx_detail = client.get(f"/api/v1/transactions/{first_tx_id}")
    assert tx_detail.status_code == 200
    assert tx_detail.json()["transaction"]["transaction_id"] == first_tx_id

    for endpoint in (
        "/api/v1/analytics/transactions",
        "/api/v1/analytics/customers",
        "/api/v1/analytics/merchants",
        "/api/v1/insights",
        "/api/v1/risk/summary",
        "/api/v1/risk/alerts",
        "/api/v1/health",
    ):
        resp = client.get(endpoint)
        assert resp.status_code == 200, f"{endpoint} failed: {resp.text}"


def test_duplicate_ingest_rejected_and_logged(api_client):
    client, ds = api_client
    sample_acc = ds.accounts.iloc[0]
    sample_merch = ds.merchants.iloc[0]

    payload = {
        "transaction_id": "TXN_LIVE_TEST_001",
        "customer_id": sample_acc["customer_id"],
        "account_id": sample_acc["account_id"],
        "merchant_id": sample_merch["merchant_id"],
        "tx_timestamp": datetime.now(timezone.utc).isoformat(),
        "amount": 2500.50,
        "currency": "INR",
        "payment_method": "UPI",
        "transaction_type": "DEBIT",
        "location_city": "Mumbai",
        "device_id": "DEV_TEST_01",
        "channel": "MOBILE",
        "transaction_status": "SUCCESS",
        "processing_time_ms": 145,
        "is_refund": False,
        "is_simulated": True,
    }
    first = client.post("/api/v1/transactions/ingest", json=payload)
    assert first.status_code == 201

    dup = client.post("/api/v1/transactions/ingest", json=payload)
    assert dup.status_code == 422

    health = client.get("/api/v1/health").json()
    assert health["records"]["data_quality_failures"] >= 1


def test_investigation_workflow_and_audit_trail(api_client):
    client, _ = api_client
    inv_list = client.get("/api/v1/investigations").json()["investigations"]
    assert len(inv_list) >= 1

    inv_id = inv_list[0]["investigation_id"]
    upd = client.patch(
        f"/api/v1/investigations/{inv_id}",
        json={
            "status": "UNDER_REVIEW",
            "assigned_analyst": "Aarav Mehta",
            "analyst_notes": "Checking customer device history.",
            "changed_by": "Aarav Mehta",
        },
    )
    assert upd.status_code == 200
    assert upd.json()["new_status"] == "UNDER_REVIEW"

    detail = client.get(f"/api/v1/investigations/{inv_id}").json()
    assert detail["investigation"]["status"] == "UNDER_REVIEW"
    assert len(detail["audit_history"]) >= 2


def test_websocket_connection_and_ping(api_client):
    client, _ = api_client
    with client.websocket_connect("/ws/transactions") as ws:
        hello = ws.receive_json()
        assert hello["type"] == "connection_established"
        assert hello["is_simulated"] is True
        ws.send_text("ping")
        pong = ws.receive_json()
        assert pong["type"] == "pong"
