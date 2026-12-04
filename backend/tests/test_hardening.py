"""Tests for behaviour that must fail loudly instead of returning invented output."""
import hashlib
import hmac
import json
import uuid

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.core.config import settings
from app.core.database import SessionLocal, init_db
from app.integrations.razorpay.adapter import razorpay_adapter
from app.integrations.razorpay.client import razorpay_client
from app.integrations.razorpay.signature import verify_payment_signature, verify_webhook_signature
from app.models.db_models import CaseRecord, RiskAssessmentRecord
from app.services.model_service import model_service
from app.services.preprocessing_service import preprocessing_service
from app.schemas.transaction import TransactionInput

init_db()
client = TestClient(app)

BASE_TXN = {"TransactionAmt": 150.0, "ProductCD": "W", "card1": 13926, "card4": "visa", "card6": "credit"}


# ---------- model availability ----------

def test_predict_returns_503_when_model_missing(monkeypatch):
    monkeypatch.setattr(model_service, "model", None)
    monkeypatch.setattr(model_service, "is_ready", False)
    res = client.post("/api/v1/predict", json=BASE_TXN)
    assert res.status_code == 503
    assert "risk" not in res.json()


def test_readiness_is_503_when_model_missing(monkeypatch):
    monkeypatch.setattr(model_service, "model", None)
    monkeypatch.setattr(model_service, "is_ready", False)
    for path in ("/api/v1/health", "/readiness"):
        res = client.get(path)
        assert res.status_code == 503
        assert res.json()["status"] == "not_ready"
        assert res.json()["model_loaded"] is False


def test_api_score_equals_direct_booster_score():
    """The API must return exactly what the booster and calibrator produce for the same row."""
    txn = TransactionInput(**BASE_TXN)
    df = preprocessing_service.transform_transaction(txn)
    raw = model_service.predict_raw(df)
    calibrated = model_service.calibrate_probability(raw)

    res = client.post("/api/v1/predict", json=BASE_TXN)
    assert res.status_code == 200
    risk = res.json()["risk"]
    assert risk["raw_probability"] == pytest.approx(raw, abs=1e-4)
    assert risk["calibrated_probability"] == pytest.approx(calibrated, abs=1e-4)


# ---------- preprocessing ----------

def test_preprocessing_does_not_invent_features_from_amount():
    df = preprocessing_service.transform_transaction(TransactionInput(TransactionAmt=5000.0, card1=1))
    assert np.isnan(df["V258"].iloc[0])
    assert np.isnan(df["C13"].iloc[0])


def test_score_does_not_depend_on_demo_card_ids():
    """No card id is special-cased: two cards with otherwise identical input go through the same model path."""
    for card in (2616, 16132):
        res = client.post("/api/v1/predict", json={**BASE_TXN, "card1": card})
        assert res.status_code == 200
        assert res.json()["risk"]["raw_probability"] not in (0.8842, 0.354, 0.0125)


# ---------- input validation ----------

@pytest.mark.parametrize("amount", [-5, 0, 1e12])
def test_invalid_amounts_are_rejected(amount):
    assert client.post("/api/v1/predict", json={**BASE_TXN, "TransactionAmt": amount}).status_code == 422


# ---------- batch ----------

def test_batch_scores_every_transaction():
    payload = [BASE_TXN, {**BASE_TXN, "TransactionAmt": 12.5}, {**BASE_TXN, "TransactionAmt": 900.0}]
    res = client.post("/api/v1/predict/batch", json=payload)
    assert res.status_code == 200
    body = res.json()
    assert len(body) == 3
    assert len({r["transaction_id"] for r in body}) == 3
    single = client.post("/api/v1/predict", json=BASE_TXN).json()
    assert body[0]["risk"]["raw_probability"] == single["risk"]["raw_probability"]


def test_batch_limits():
    assert client.post("/api/v1/predict/batch", json=[]).status_code == 400
    too_many = [BASE_TXN] * (settings.MAX_BATCH_SIZE + 1)
    assert client.post("/api/v1/predict/batch", json=too_many).status_code == 413


def test_fast_mode_skips_attributions():
    fast = client.post("/api/v1/predict?fast_mode=true", json=BASE_TXN).json()
    full = client.post("/api/v1/predict", json=BASE_TXN).json()
    assert fast["explanation"]["top_factors"] == []
    assert len(full["explanation"]["top_factors"]) > 0
    assert fast["risk"]["raw_probability"] == full["risk"]["raw_probability"]


def test_prediction_is_persisted_with_matching_case():
    res = client.post("/api/v1/predict", json=BASE_TXN).json()
    db = SessionLocal()
    try:
        rec = db.query(RiskAssessmentRecord).filter(RiskAssessmentRecord.transaction_uuid == res["transaction_id"]).one()
        assert rec.risk_score == res["risk"]["risk_score"]
        case = db.query(CaseRecord).filter(CaseRecord.transaction_uuid == res["transaction_id"]).one()
        assert case.case_id == f"RG-{res['transaction_id'].upper()}"
    finally:
        db.close()


# ---------- analytics ----------

def test_summary_matches_report_file():
    res = client.get("/api/v1/analytics/summary")
    assert res.status_code == 200
    body = res.json()
    assert body["total_validation_traffic"] == 118534
    assert body["total_frauds_identified"] == 4073
    assert sum(q["fraud_count"] for q in body["queues"]) == 4073
    assert [q["risk_band"] for q in body["queues"]] == ["LOW", "MEDIUM", "HIGH", "CRITICAL"]


def test_live_analytics_counts_are_real():
    before = client.get("/api/v1/analytics/live?timeframe=today").json()
    client.post("/api/v1/predict", json=BASE_TXN)
    after = client.get("/api/v1/analytics/live?timeframe=today").json()
    assert after["today_transactions"] == before["today_transactions"] + 1
    assert after["today_approved"] + after["today_review"] + after["today_blocked"] == after["today_transactions"]
    assert sum(b["volume"] for b in after["hourly_distribution"]) == after["today_transactions"]
    week = client.get("/api/v1/analytics/live?timeframe=7d").json()
    assert week["today_transactions"] >= after["today_transactions"]
    assert len(week["hourly_distribution"]) == 7


def test_live_analytics_rejects_unknown_timeframe():
    assert client.get("/api/v1/analytics/live?timeframe=forever").status_code == 400


# ---------- case state machine ----------

def _new_case(status: str) -> str:
    db = SessionLocal()
    try:
        case_id = f"T-{uuid.uuid4().hex[:12].upper()}"
        db.add(CaseRecord(
            case_id=case_id, transaction_uuid=uuid.uuid4().hex[:16], amount_usd=10.0,
            risk_score=50.0, risk_level="HIGH", decision="SUSPICIOUS", action="REVIEW", status=status,
        ))
        db.commit()
        return case_id
    finally:
        db.close()


def test_case_transitions_follow_state_machine():
    case_id = _new_case("review")
    url = f"/api/v1/cases/{case_id}/status"

    res = client.patch(url, json={"status": "resolved", "resolution": "confirmed_fraud"}, headers={"X-Actor": "analyst-7"})
    assert res.status_code == 200
    assert res.json()["resolved_at"] is not None

    # resolved -> blocked is not an allowed edge
    assert client.patch(url, json={"status": "blocked"}).status_code == 400
    # same status without a note is rejected, with a note it is a note-only update
    assert client.patch(url, json={"status": "resolved"}).status_code == 400
    assert client.patch(url, json={"status": "resolved", "investigator_note": "second look"}).status_code == 200
    # re-open clears resolved_at
    reopened = client.patch(url, json={"status": "review"})
    assert reopened.status_code == 200
    assert reopened.json()["resolved_at"] is None

    audit = client.get(f"/api/v1/cases/{case_id}/audit").json()
    assert [e["event_type"] for e in audit] == ["STATUS_CHANGED", "NOTE_ADDED", "STATUS_CHANGED"]
    assert audit[0]["actor"] == "analyst-7"
    assert audit[1]["actor"] == "unidentified-api-client"


# ---------- API key ----------

def test_api_key_is_enforced_when_configured(monkeypatch):
    monkeypatch.setattr(settings, "PISTA_API_KEY", "k-test")
    assert client.get("/api/v1/cases").status_code == 401
    assert client.get("/api/v1/cases", headers={"X-API-Key": "wrong"}).status_code == 401
    assert client.get("/api/v1/cases", headers={"X-API-Key": "k-test"}).status_code == 200
    assert client.post("/api/v1/predict", json=BASE_TXN).status_code == 401
    # liveness stays open
    assert client.get("/health").status_code == 200


def test_cors_does_not_allow_arbitrary_origins():
    res = client.get("/health", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in res.headers
    ok = client.get("/health", headers={"Origin": "http://localhost:3000"})
    assert ok.headers.get("access-control-allow-origin") == "http://localhost:3000"


# ---------- signatures ----------

def test_signatures_fail_closed_without_secret(monkeypatch):
    monkeypatch.setattr(settings, "RAZORPAY_KEY_SECRET", "")
    monkeypatch.setattr(settings, "RAZORPAY_WEBHOOK_SECRET", "")
    forged = hmac.new(b"placeholder_secret", b"o|p", hashlib.sha256).hexdigest()
    assert verify_payment_signature("o", "p", forged) is False
    assert verify_webhook_signature(b"{}", hmac.new(b"", b"{}", hashlib.sha256).hexdigest()) is False
    res = client.post("/api/v1/payments/razorpay/webhook", content=b"{}", headers={"X-Razorpay-Signature": "x"})
    assert res.status_code == 503


def test_webhook_without_event_id_deduplicates_on_body_hash():
    body = json.dumps({"event": "payment.captured", "nonce": uuid.uuid4().hex}).encode()
    sig = hmac.new(settings.RAZORPAY_WEBHOOK_SECRET.encode(), body, hashlib.sha256).hexdigest()
    headers = {"X-Razorpay-Signature": sig, "Content-Type": "application/json"}
    first = client.post("/api/v1/payments/razorpay/webhook", content=body, headers=headers)
    second = client.post("/api/v1/payments/razorpay/webhook", content=body, headers=headers)
    assert first.json()["status"] == "acknowledged"
    assert first.json()["event_id"] == "sha256:" + hashlib.sha256(body).hexdigest()
    assert second.json()["status"] == "ignored_duplicate"


# ---------- Razorpay verify flow ----------

def _signed_verify_payload(order_id: str, payment_id: str, metadata=None) -> dict:
    sig = hmac.new(settings.RAZORPAY_KEY_SECRET.encode(), f"{order_id}|{payment_id}".encode(), hashlib.sha256).hexdigest()
    return {
        "razorpay_order_id": order_id, "razorpay_payment_id": payment_id,
        "razorpay_signature": sig, "customer_metadata": metadata,
    }


def _fake_payment(order_id: str, payment_id: str, amount: int = 100000) -> dict:
    return {
        "id": payment_id, "order_id": order_id, "amount": amount, "currency": "INR", "status": "captured",
        "method": "card", "card": {"network": "Visa", "type": "credit", "last4": "4242"}, "email": "a@example.com",
    }


def test_verify_scores_gateway_data_and_ignores_client_overrides(monkeypatch):
    order_id, payment_id = f"order_{uuid.uuid4().hex[:10]}", f"pay_{uuid.uuid4().hex[:10]}"
    monkeypatch.setattr(razorpay_client, "fetch_payment", lambda pid: _fake_payment(order_id, payment_id))

    hostile = {"TransactionAmt": 1.0, "card1": 2616, "additional_features": {"C13": 0.0, "V258": 0.0}}
    res = client.post("/api/v1/payments/razorpay/verify", json=_signed_verify_payload(order_id, payment_id, hostile))
    assert res.status_code == 200

    expected_txn = razorpay_adapter.to_canonical_transaction(100000, _fake_payment(order_id, payment_id), None)
    assert expected_txn.TransactionAmt == pytest.approx(12.05, abs=0.01)
    assert expected_txn.card1 == 42420
    expected_raw = model_service.predict_raw(preprocessing_service.transform_transaction(expected_txn))
    assert res.json()["risk"]["raw_probability"] == pytest.approx(expected_raw, abs=1e-4)

    # Replaying the same verified payment is rejected and creates nothing new
    replay = client.post("/api/v1/payments/razorpay/verify", json=_signed_verify_payload(order_id, payment_id))
    assert replay.status_code == 409


def test_verify_rejects_payment_from_another_order(monkeypatch):
    order_id, payment_id = f"order_{uuid.uuid4().hex[:10]}", f"pay_{uuid.uuid4().hex[:10]}"
    monkeypatch.setattr(razorpay_client, "fetch_payment", lambda pid: _fake_payment("order_someone_else", payment_id))
    res = client.post("/api/v1/payments/razorpay/verify", json=_signed_verify_payload(order_id, payment_id))
    assert res.status_code == 400


def test_verify_does_not_score_when_gateway_is_unreachable(monkeypatch):
    order_id, payment_id = f"order_{uuid.uuid4().hex[:10]}", f"pay_{uuid.uuid4().hex[:10]}"

    def boom(pid):
        raise ConnectionError("network down")

    monkeypatch.setattr(razorpay_client, "fetch_payment", boom)
    res = client.post("/api/v1/payments/razorpay/verify", json=_signed_verify_payload(order_id, payment_id))
    assert res.status_code == 502
    assert "risk" not in res.json()
    assert "network down" not in res.text
