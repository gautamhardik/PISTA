import math
import os
import re
from datetime import datetime, timedelta, timezone
from typing import Optional
from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session
import pandas as pd

from app.core.config import settings
from app.core.database import get_session
from app.core.logging import logger
from app.db.repositories import CaseRepository, RiskAssessmentRepository
from app.models.db_models import CaseRecord, RiskAssessmentRecord

router = APIRouter()

class CaseStatusUpdate(BaseModel):
    status: str # "review", "blocked", "resolved"
    resolution: Optional[str] = None # "confirmed_legitimate", "confirmed_fraud", "false_positive", "customer_verified"
    investigator_note: Optional[str] = None

# Case state machine. A status change must follow one of these edges.
#   open     -> review | blocked | resolved
#   review   -> blocked | resolved
#   blocked  -> review (re-open) | resolved (e.g. false positive)
#   resolved -> review (re-open only)
# A PATCH that keeps the current status is accepted only as a note/resolution update.
VALID_TRANSITIONS = {
    "open": ["review", "blocked", "resolved"],
    "review": ["blocked", "resolved"],
    "blocked": ["review", "resolved"],
    "resolved": ["review"],
}

# Policy action per risk band, as applied by RiskService.
BAND_ACTIONS = {"LOW": "APPROVE", "MEDIUM": "REVIEW", "HIGH": "REVIEW", "CRITICAL": "BLOCK"}

_CACHED_ANALYTICS_SUMMARY = None

@router.get("/analytics/summary", summary="Validation-Set Risk Band Summary")
async def get_analytics_summary():
    """
    Per-band counts on the validation set, read from the CSV exported by Notebook 4.

    These are offline numbers, not live traffic. The same validation set was used to fit
    the calibrator and choose thresholds, so the band fraud rates are in-sample.
    Answers 503 when the report file is missing: no substitute numbers are served.
    """
    global _CACHED_ANALYTICS_SUMMARY
    if _CACHED_ANALYTICS_SUMMARY is not None:
        return _CACHED_ANALYTICS_SUMMARY

    summary_path = settings.VALIDATION_SUMMARY_PATH
    if not os.path.exists(summary_path):
        raise HTTPException(status_code=503, detail="Validation summary report is not available on this deployment.")

    try:
        df_q = pd.read_csv(summary_path)
        queues = []
        for row in df_q.to_dict(orient="records"):
            band = re.sub(r"^\d+_", "", str(row["risk_band"]))
            queues.append({
                "risk_band": band,
                "tx_volume": int(row["tx_volume"]),
                "fraud_count": int(row["fraud_count"]),
                "fraud_rate": round(float(row["fraud_count"]) / float(row["tx_volume"]), 6) if row["tx_volume"] else None,
                "traffic_share_pct": round(float(row["traffic_share_pct"]), 4),
                "fraud_capture_share_pct": round(float(row["fraud_capture_share_pct"]), 4),
                "action": BAND_ACTIONS.get(band, "REVIEW"),
            })
    except Exception:
        logger.exception("Could not read validation summary report")
        raise HTTPException(status_code=503, detail="Validation summary report could not be read.")

    _CACHED_ANALYTICS_SUMMARY = {
        "status": "active",
        "source": "risk_band_operational_summary.csv (Notebook 4, validation set)",
        "note": "Offline validation counts, not live traffic. Band fraud rates are in-sample: the calibrator was fit on this same set.",
        "total_validation_traffic": int(df_q["tx_volume"].sum()),
        "total_frauds_identified": int(df_q["fraud_count"].sum()),
        "queues": queues,
    }
    return _CACHED_ANALYTICS_SUMMARY


def _p95(values: list) -> Optional[float]:
    """Nearest-rank 95th percentile; None when there is no data."""
    if not values:
        return None
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, math.ceil(0.95 * len(ordered)) - 1)]


@router.get("/analytics/live", summary="Operational Counts From Recorded Transactions")
async def get_live_analytics(timeframe: str = "today", session: Session = Depends(get_session)):
    """
    Counts and latencies computed only from transactions recorded in the database inside
    the requested window (`today` since 00:00 UTC, `7d`, `30d`). Nothing is scaled or
    floored: an empty database returns zeros, and latency fields are null without data.
    The `today_*` key names are kept for client compatibility and cover the whole window.
    """
    tf = timeframe.lower()
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    if tf == "today":
        window_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    elif tf == "7d":
        window_start = (now - timedelta(days=6)).replace(hour=0, minute=0, second=0, microsecond=0)
    elif tf == "30d":
        window_start = (now - timedelta(days=29)).replace(hour=0, minute=0, second=0, microsecond=0)
    else:
        raise HTTPException(status_code=400, detail="timeframe must be one of: today, 7d, 30d")

    rows = (
        session.query(
            RiskAssessmentRecord.action,
            RiskAssessmentRecord.risk_score,
            RiskAssessmentRecord.total_latency_ms,
            RiskAssessmentRecord.created_at,
        )
        .filter(RiskAssessmentRecord.created_at >= window_start)
        .all()
    )
    total_cases = session.query(CaseRecord).filter(CaseRecord.created_at >= window_start).count()

    total = len(rows)
    latencies = [r.total_latency_ms for r in rows if r.total_latency_ms and r.total_latency_ms > 0]

    # Real time buckets: one per hour for today, one per day otherwise.
    if tf == "today":
        labels = [f"{h:02d}:00" for h in range(now.hour + 1)]
        bucket_format = "%H:00"
    else:
        days = (now.date() - window_start.date()).days + 1
        labels = [(window_start + timedelta(days=d)).strftime("%Y-%m-%d") for d in range(days)]
        bucket_format = "%Y-%m-%d"

    buckets = {label: [] for label in labels}
    for r in rows:
        label = r.created_at.strftime(bucket_format)
        if label in buckets:
            buckets[label].append(r.total_latency_ms or 0.0)

    trend = []
    for label in labels:
        lat = [v for v in buckets[label] if v > 0]
        p95 = _p95(lat)
        trend.append({"hour": label, "volume": len(buckets[label]), "p95": round(p95, 1) if p95 is not None else None})

    p95_all = _p95(latencies)
    return {
        "status": "active",
        "timeframe": tf,
        "window_start_utc": window_start.isoformat(),
        "today_transactions": total,
        "today_approved": sum(1 for r in rows if r.action == "APPROVE"),
        "today_review": sum(1 for r in rows if r.action == "REVIEW"),
        "today_blocked": sum(1 for r in rows if r.action == "BLOCK"),
        "total_cases": total_cases,
        "avg_risk_score": round(sum(r.risk_score for r in rows) / total, 2) if total else None,
        "p95_latency_ms": round(p95_all, 2) if p95_all is not None else None,
        "mean_latency_ms": round(sum(latencies) / len(latencies), 2) if latencies else None,
        "hourly_distribution": trend,
    }

@router.get("/cases", summary="List Persistent Operational Cases")
async def list_cases(session: Session = Depends(get_session)):
    """Lists the most recent cases stored in the database."""
    case_repo = CaseRepository(session)
    cases = case_repo.list_recent(limit=50)
    return [
        {
            "id": c.case_id,
            "transaction_id": c.transaction_uuid,
            "razorpay_payment_id": c.razorpay_payment_id,
            "amount": c.amount_usd,
            "risk_score": c.risk_score,
            "risk_level": c.risk_level,
            "decision": c.decision,
            "action": c.action,
            "status": c.status,
            "resolution": c.resolution,
            "investigator_note": c.investigator_note,
            "resolved_at": c.resolved_at.isoformat() if c.resolved_at else None,
            "created_at": c.created_at.isoformat()
        }
        for c in cases
    ]

@router.get("/cases/{case_id}/audit", summary="Get Case Audit Event Trail")
async def get_case_audit(case_id: str, session: Session = Depends(get_session)):
    """Returns chronological audit events and state transitions for an investigation case."""
    from app.db.repositories import CaseAuditRepository
    audit_repo = CaseAuditRepository(session)
    events = audit_repo.list_by_case(case_id)
    return [
        {
            "id": e.id,
            "case_id": e.case_id,
            "event_type": e.event_type,
            "previous_status": e.previous_status,
            "new_status": e.new_status,
            "actor": e.actor,
            "reason": e.reason,
            "note": e.note,
            "created_at": e.created_at.isoformat()
        }
        for e in events
    ]

@router.patch("/cases/{case_id}/status", summary="Investigator Case Resolution & Audit Logging")
async def update_case_status(
    case_id: str,
    update_req: CaseStatusUpdate,
    session: Session = Depends(get_session),
    x_actor: Optional[str] = Header(None, alias="X-Actor"),
):
    """
    Changes a case status along the edges in VALID_TRANSITIONS and records an audit event.

    The actor is taken from the optional `X-Actor` header. It is a self-declared label:
    the API has no user accounts, so the audit trail cannot prove who acted.
    """
    from app.db.repositories import CaseAuditRepository
    case_repo = CaseRepository(session)
    audit_repo = CaseAuditRepository(session)

    case_record = case_repo.get_by_case_id(case_id)
    if not case_record:
        raise HTTPException(status_code=404, detail=f"Case {case_id} not found.")

    target_status = update_req.status.lower()
    current_status = case_record.status.lower()
    actor = (x_actor or "").strip()[:64] or "unidentified-api-client"

    is_note_only = target_status == current_status
    if is_note_only:
        if not (update_req.resolution or update_req.investigator_note):
            raise HTTPException(
                status_code=400,
                detail=f"Case is already '{current_status}'. Send a note or resolution to update it without changing status."
            )
    elif target_status not in VALID_TRANSITIONS.get(current_status, []):
        raise HTTPException(
            status_code=400,
            detail=f"Invalid state transition: Cannot transition case from '{current_status}' to '{target_status}'. Valid targets are: {VALID_TRANSITIONS.get(current_status, [])}"
        )

    updated = case_repo.update_status(
        case_id=case_id,
        new_status=target_status,
        resolution=update_req.resolution,
        note=update_req.investigator_note
    )

    # Record Audit Event
    audit_repo.log_event(
        case_id=case_id,
        event_type="NOTE_ADDED" if is_note_only else "STATUS_CHANGED",
        previous_status=current_status,
        new_status=target_status,
        actor=actor,
        reason=update_req.resolution or "Manual triage review",
        note=update_req.investigator_note
    )
    session.commit()

    return {
        "status": "success",
        "case_id": updated.case_id,
        "new_status": updated.status,
        "resolution": updated.resolution,
        "investigator_note": updated.investigator_note,
        "resolved_at": updated.resolved_at.isoformat() if updated.resolved_at else None,
        "updated_at": updated.updated_at.isoformat()
    }

@router.get("/activity", summary="List Persistent Operational Activity Stream")
async def list_activity(session: Session = Depends(get_session)):
    """Lists the most recent decision events stored in the database."""
    risk_repo = RiskAssessmentRepository(session)
    assessments = risk_repo.list_recent(limit=50)

    return [
        {
            "transaction_id": a.transaction_uuid,
            "razorpay_order_id": a.razorpay_order_id,
            "razorpay_payment_id": a.razorpay_payment_id,
            "risk": {
                "raw_probability": a.raw_probability,
                "calibrated_probability": a.calibrated_probability,
                "risk_score": a.risk_score,
                "risk_level": a.risk_level
            },
            "decision": {
                "decision": a.decision,
                "action": a.action,
                "policy_rule": a.policy_rule
            },
            "explanation": {
                "summary": f"Risk score {a.risk_score:.1f}/100 evaluated under {a.decision} policy.",
                "top_factors": []
            },
            "telemetry": {
                "inference_latency_ms": a.inference_latency_ms,
                "total_latency_ms": a.total_latency_ms
            },
            "model": {
                "name": a.model_name,
                "version": a.model_version
            },
            "created_at": a.created_at.isoformat()
        }
        for a in assessments
    ]

@router.get("/analytics/drift", summary="Continuous Model Drift & Population Stability Index (PSI)")
async def get_model_drift(session: Session = Depends(get_session)):
    """
    Population Stability Index of the risk scores of the 200 most recent recorded
    transactions against the reference distribution defined in DriftService.
    """
    from app.services.drift_service import drift_service
    risk_repo = RiskAssessmentRepository(session)
    recent = risk_repo.list_recent(limit=200)
    scores = [a.risk_score for a in recent] if recent else []
    return drift_service.calculate_psi(scores)
