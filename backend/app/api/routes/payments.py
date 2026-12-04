import hashlib
import json
from datetime import datetime, timezone
from typing import Dict, Any, Optional
from pydantic import BaseModel, Field
from fastapi import APIRouter, Depends, HTTPException, Request, Header, BackgroundTasks
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_session, SessionLocal
from app.core.logging import logger
from app.core.security import require_api_key
from app.services.model_service import ModelNotReadyError
from app.services.razorpay_service import (
    razorpay_service,
    RazorpayNotConfiguredError,
    PaymentGatewayError,
    PaymentAlreadyVerifiedError,
)
from app.integrations.razorpay.signature import verify_webhook_signature
from app.schemas.prediction import PredictionResponse
from app.models.db_models import WebhookEventRecord, PaymentRecord

router = APIRouter(prefix="/payments/razorpay", tags=["Razorpay Test Integration"])

class CreateOrderRequest(BaseModel):
    amount_inr: float = Field(..., gt=0, le=10_000_000, allow_inf_nan=False)
    currency: str = "INR"
    receipt: Optional[str] = Field(None, max_length=40)

class CreateOrderResponse(BaseModel):
    order_id: str
    key_id: str
    amount_paise: int
    amount_inr: float
    currency: str
    receipt: str

class VerifyPaymentRequest(BaseModel):
    razorpay_order_id: str
    razorpay_payment_id: str
    razorpay_signature: str
    # Untrusted client context. See RazorpayTransactionAdapter for what is honoured.
    customer_metadata: Optional[Dict[str, Any]] = None

# Plain `def` routes: the Razorpay client uses blocking HTTP, so these run in a worker thread.
@router.post("/order", response_model=CreateOrderResponse, dependencies=[Depends(require_api_key)])
def create_order(req: CreateOrderRequest, session: Session = Depends(get_session)):
    """Creates a Razorpay Test Mode order server-side."""
    try:
        return razorpay_service.create_order(
            amount_inr=req.amount_inr,
            currency=req.currency,
            receipt=req.receipt,
            session=session
        )
    except RazorpayNotConfiguredError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except PaymentGatewayError as e:
        raise HTTPException(status_code=502, detail=str(e))
    except Exception:
        logger.exception("Order creation failed")
        raise HTTPException(status_code=500, detail="Order creation failed. See server logs.")

@router.post("/verify", response_model=PredictionResponse, dependencies=[Depends(require_api_key)])
def verify_payment(req: VerifyPaymentRequest, session: Session = Depends(get_session)):
    """
    Verifies the Razorpay Standard Checkout HMAC-SHA256 signature, confirms the payment
    against the order with Razorpay, and scores it once.
    """
    try:
        return razorpay_service.verify_and_score_payment(
            order_id=req.razorpay_order_id,
            payment_id=req.razorpay_payment_id,
            signature=req.razorpay_signature,
            customer_metadata=req.customer_metadata,
            session=session
        )
    except RazorpayNotConfiguredError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except ModelNotReadyError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except PaymentAlreadyVerifiedError as e:
        raise HTTPException(status_code=409, detail=str(e))
    except PaymentGatewayError as e:
        raise HTTPException(status_code=502, detail=str(e))
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception:
        logger.exception("Payment verification failed")
        raise HTTPException(status_code=500, detail="Payment verification failed. See server logs.")

def process_webhook_async(event_id: str, event_type: str, payload: Dict[str, Any]):
    """
    Background handler for webhook reconciliation, run after the 200 acknowledgment.
    Handles a payment event arriving before the order was stored by creating the payment row.
    """
    bg_session = SessionLocal()
    try:
        payment_entity = payload.get("payload", {}).get("payment", {}).get("entity", {})
        order_id = payment_entity.get("order_id")
        payment_id = payment_entity.get("id")

        if order_id and payment_id:
            pay_rec = bg_session.query(PaymentRecord).filter(PaymentRecord.razorpay_order_id == order_id).first()
            if pay_rec:
                pay_rec.razorpay_payment_id = payment_id
                pay_rec.status = payment_entity.get("status", "captured")
                bg_session.add(pay_rec)
            else:
                new_pay = PaymentRecord(
                    razorpay_order_id=order_id,
                    razorpay_payment_id=payment_id,
                    status=payment_entity.get("status", "captured"),
                    amount_paise=payment_entity.get("amount", 0),
                    currency=payment_entity.get("currency", "INR"),
                    payment_method=payment_entity.get("method", "card")
                )
                bg_session.add(new_pay)

        # Mark the event processed only after reconciliation succeeded.
        rec = bg_session.query(WebhookEventRecord).filter(WebhookEventRecord.event_id == event_id).first()
        if rec:
            rec.processed = True
            rec.processed_at = datetime.now(timezone.utc).replace(tzinfo=None)
            bg_session.add(rec)

        bg_session.commit()
        logger.info(f"Webhook processing completed for event: {event_type} (ID: {event_id})")
    except Exception as e:
        logger.error(f"Error in background webhook processing for event {event_id}: {e}")
        bg_session.rollback()
    finally:
        bg_session.close()

@router.post("/webhook")
async def handle_webhook(
    request: Request,
    background_tasks: BackgroundTasks,
    x_razorpay_signature: Optional[str] = Header(None, alias="X-Razorpay-Signature"),
    x_razorpay_event_id: Optional[str] = Header(None, alias="X-Razorpay-Event-Id"),
    session: Session = Depends(get_session)
):
    """
    Razorpay webhook endpoint:
    1. Reads the raw body bytes.
    2. Validates the HMAC-SHA256 signature against RAZORPAY_WEBHOOK_SECRET.
    3. Deduplicates on `X-Razorpay-Event-Id` (or a SHA-256 of the body), enforced by a unique constraint.
    4. Queues reconciliation as a background task and acknowledges with 200.
    """
    if not settings.RAZORPAY_WEBHOOK_SECRET:
        raise HTTPException(status_code=503, detail="Webhook secret is not configured.")

    raw_body = await request.body()

    if not x_razorpay_signature:
        raise HTTPException(status_code=400, detail="Missing X-Razorpay-Signature header")

    # Verify the signature on the raw bytes, before parsing
    if not verify_webhook_signature(raw_body, x_razorpay_signature, settings.RAZORPAY_WEBHOOK_SECRET):
        logger.warning("Invalid Razorpay webhook signature received")
        raise HTTPException(status_code=401, detail="Invalid webhook signature")

    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON body")
    if not isinstance(payload, dict):
        raise HTTPException(status_code=400, detail="Invalid JSON body")

    # Stable event id: header, then payload id, then a content hash (identical across restarts)
    event_id = (
        x_razorpay_event_id
        or payload.get("event_id")
        or payload.get("id")
        or "sha256:" + hashlib.sha256(raw_body).hexdigest()
    )
    event_id = str(event_id)[:128]
    event_type = str(payload.get("event", "unknown"))

    # Idempotency: the unique constraint on event_id decides, so concurrent duplicates cannot both insert
    session.add(WebhookEventRecord(
        event_id=event_id,
        event_type=event_type,
        signature_valid=True,
        processed=False,
        payload_json=json.dumps(payload)
    ))
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        logger.info(f"Duplicate webhook event {event_id} received; acknowledged without reprocessing.")
        return {"status": "ignored_duplicate", "event_id": event_id}

    background_tasks.add_task(process_webhook_async, event_id, event_type, payload)

    logger.info(f"Webhook {event_type} (ID: {event_id}) verified and queued.")
    return {"status": "acknowledged", "event_id": event_id, "event_type": event_type}
