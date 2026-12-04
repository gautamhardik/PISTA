import time
import uuid
import json
from fastapi import APIRouter, HTTPException, BackgroundTasks
from typing import List

from app.schemas.transaction import TransactionInput
from app.schemas.prediction import PredictionResponse, ModelInfo, PerformanceTelemetry, Explanation
from app.services.model_service import model_service, ModelNotReadyError
from app.services.preprocessing_service import preprocessing_service
from app.services.risk_service import risk_service
from app.services.explanation_service import explanation_service
from app.services.velocity_cache import velocity_cache
from app.core.config import settings
from app.core.logging import logger
from app.core.database import SessionLocal
from app.models.db_models import TransactionRecord, RiskAssessmentRecord, CaseRecord

router = APIRouter()

# Fixed display conversion used only for the INR columns of stored records.
USD_TO_INR_DISPLAY_RATE = 83.0


def new_transaction_id() -> str:
    """16 hex characters (64 random bits): collisions are negligible at any realistic volume."""
    return uuid.uuid4().hex[:16]


def _persist_prediction(
    txn_dict: dict,
    txn_uuid: str,
    raw_prob: float,
    calibrated_prob: float,
    risk_score: float,
    risk_level: str,
    decision_val: str,
    action_val: str,
    policy_rule: str,
    model_name: str,
    model_version: str,
    factors_json: str,
    infer_latency_ms: float,
    total_latency_ms: float
):
    """Background task that writes the transaction, risk assessment and case records after the response is sent."""
    session = SessionLocal()
    try:
        amount_usd = float(txn_dict["TransactionAmt"])
        tx_rec = TransactionRecord(
            transaction_uuid=txn_uuid,
            provider="direct",
            amount_minor=int(min(round(amount_usd * USD_TO_INR_DISPLAY_RATE * 100), 2147483647)),
            amount_inr=min(round(amount_usd * USD_TO_INR_DISPLAY_RATE, 2), 999999999999.0),
            amount_usd=amount_usd,
            currency="USD",
            product_cd=txn_dict.get("ProductCD") or "W",
            card_network=txn_dict.get("card4"),
            card_type=txn_dict.get("card6"),
            email=txn_dict.get("P_emaildomain"),
            device_type=txn_dict.get("DeviceType")
        )
        session.add(tx_rec)

        risk_rec = RiskAssessmentRecord(
            transaction=tx_rec,
            transaction_uuid=txn_uuid,
            raw_probability=raw_prob,
            calibrated_probability=calibrated_prob,
            risk_score=risk_score,
            risk_level=risk_level,
            decision=decision_val,
            action=action_val,
            policy_rule=policy_rule,
            model_name=model_name,
            model_version=model_version,
            top_factors_json=factors_json,
            inference_latency_ms=infer_latency_ms,
            total_latency_ms=total_latency_ms
        )
        session.add(risk_rec)

        case_rec = CaseRecord(
            case_id=f"RG-{txn_uuid.upper()}",
            transaction=tx_rec,
            risk_assessment=risk_rec,
            transaction_uuid=txn_uuid,
            amount_usd=amount_usd,
            risk_score=risk_score,
            risk_level=risk_level,
            decision=decision_val,
            action=action_val,
            status="blocked" if action_val == "BLOCK" else "review" if action_val == "REVIEW" else "resolved"
        )
        session.add(case_rec)
        session.commit()
    except Exception as db_err:
        session.rollback()
        logger.error(f"Background prediction persistence failed for {txn_uuid}: {db_err}")
    finally:
        session.close()


def score_transaction(txn: TransactionInput, background_tasks: BackgroundTasks, fast_mode: bool = False) -> PredictionResponse:
    """Scores one transaction and queues its persistence. Shared by the single and batch routes."""
    t_start = time.perf_counter()

    # 1. Sliding-window counters for this card/address (informational, returned in the response)
    velocity = velocity_cache.record_and_get_velocity(
        card1=txn.card1,
        addr1=txn.addr1,
        amount=txn.TransactionAmt
    )

    # 2. Build the 492-column feature row
    df_features = preprocessing_service.transform_transaction(txn)

    # 3. Booster inference
    t_infer_start = time.perf_counter()
    raw_prob = model_service.predict_raw(df_features)
    infer_latency_ms = (time.perf_counter() - t_infer_start) * 1000.0

    # 4. Calibration and policy decision
    calibrated_prob = model_service.calibrate_probability(raw_prob)
    risk, decision = risk_service.evaluate_risk(raw_prob, calibrated_prob)

    # 5. Feature attributions (skipped in fast mode)
    if fast_mode:
        explanation = Explanation(
            summary=f"Transaction evaluated as {risk.risk_level} risk. Feature attributions skipped (fast_mode).",
            top_factors=[]
        )
    else:
        explanation = explanation_service.explain_transaction(df_features, risk.risk_level)

    total_latency_ms = (time.perf_counter() - t_start) * 1000.0
    txn_uuid = new_transaction_id()

    model_name = model_service.metadata.get("model_name", "PISTA-Tuned-LightGBM-Engine")
    model_version = model_service.metadata.get("model_version", "1.0.0")
    factors_json = json.dumps([f.model_dump() for f in explanation.top_factors])

    # 6. Persist after the response is sent
    background_tasks.add_task(
        _persist_prediction,
        txn.model_dump(),
        txn_uuid,
        risk.raw_probability,
        risk.calibrated_probability,
        risk.risk_score,
        risk.risk_level,
        decision.decision,
        decision.action,
        decision.policy_rule,
        model_name,
        model_version,
        factors_json,
        infer_latency_ms,
        total_latency_ms
    )

    return PredictionResponse(
        transaction_id=txn_uuid,
        model=ModelInfo(
            name=model_name,
            version=model_version,
            framework="LightGBM",
            role="PRODUCTION_ACTIVE"
        ),
        risk=risk,
        decision=decision,
        explanation=explanation,
        telemetry=PerformanceTelemetry(
            inference_latency_ms=round(infer_latency_ms, 2),
            total_latency_ms=round(total_latency_ms, 2)
        ),
        velocity=velocity
    )


def _score_or_http_error(txn: TransactionInput, background_tasks: BackgroundTasks, fast_mode: bool) -> PredictionResponse:
    try:
        return score_transaction(txn, background_tasks, fast_mode)
    except ModelNotReadyError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except Exception:
        # Full detail goes to the log, not to the client.
        logger.exception("Inference failed")
        raise HTTPException(status_code=500, detail="Inference error. See server logs.")


# Plain `def` routes: FastAPI runs them in a worker thread, so CPU-bound inference
# does not block the event loop.
@router.post("/predict", response_model=PredictionResponse, summary="Real-Time Transaction Fraud Risk Scoring")
def predict_transaction(
    txn: TransactionInput,
    background_tasks: BackgroundTasks,
    fast_mode: bool = False
):
    """
    Score a single transaction:
    1. Update the in-process sliding-window counters for the card/address key.
    2. Build the 492-column feature row.
    3. Run the LightGBM booster, then the isotonic calibrator.
    4. Map the calibrated probability to APPROVE / REVIEW / BLOCK.
    5. Compute the top feature attributions with LightGBM `pred_contrib` (skipped when `fast_mode=true`).
    6. Persist the result in a background task.

    Answers 503 when no model is loaded.
    """
    return _score_or_http_error(txn, background_tasks, fast_mode)


@router.post("/predict/batch", response_model=List[PredictionResponse], summary="Batch Transaction Scoring")
def predict_batch(
    txns: List[TransactionInput],
    background_tasks: BackgroundTasks,
    fast_mode: bool = False
):
    """Score up to MAX_BATCH_SIZE transactions, one after another, in request order."""
    if not txns:
        raise HTTPException(status_code=400, detail="Batch is empty.")
    if len(txns) > settings.MAX_BATCH_SIZE:
        raise HTTPException(
            status_code=413,
            detail=f"Batch too large: {len(txns)} transactions, maximum is {settings.MAX_BATCH_SIZE}."
        )
    return [_score_or_http_error(txn, background_tasks, fast_mode) for txn in txns]
