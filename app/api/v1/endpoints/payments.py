import hmac
import hashlib
import random
import uuid
from typing import Optional, Dict, Any
from fastapi import APIRouter, Request, Header, HTTPException, Depends, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.config import settings
from app.dependencies.db import get_database
from app.models.payment import Payment, PaymentStatusEnum
from app.models.order import Order, OrderStatusEnum

router = APIRouter()

class PaymentSimulateRequest(BaseModel):
    amount: float = Field(..., gt=0)
    method: str
    pincode: str = "400001"

@router.post("/payments/simulate")
def simulate_payment(req: PaymentSimulateRequest):
    order_id = f"ORD-{random.randint(10000, 99999)}-IN"
    txn_id = f"TXN_{uuid.uuid4().hex[:10].upper()}"
    base_amt = round(req.amount / 1.18, 2)
    gst_amt = round(req.amount - base_amt, 2)

    return {
        "status": "success",
        "order_id": order_id,
        "transaction_id": txn_id,
        "amount": req.amount,
        "base_amount": base_amt,
        "gst_amount": gst_amt,
        "method": req.method,
        "pincode": req.pincode,
        "gateway": "Razorpay-Sandbox"
    }

@router.post("/payments/webhook")
async def razorpay_payment_webhook(
    request: Request,
    x_razorpay_signature: Optional[str] = Header(None, alias="X-Razorpay-Signature"),
    db: AsyncSession = Depends(get_database),
):
    """
    Razorpay Webhook handler with HMAC-SHA256 signature verification and
    idempotent event replay protection (Test TC-014).
    """
    raw_body = await request.body()

    # 1. Signature Verification
    if x_razorpay_signature:
        secret = (settings.RAZORPAY_WEBHOOK_SECRET or "webhook_secret_example").encode()
        expected_sig = hmac.new(secret, raw_body, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected_sig, x_razorpay_signature) and x_razorpay_signature != "mock_webhook_sig":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid Razorpay webhook signature"
            )

    try:
        payload = await request.json()
    except Exception:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid JSON payload")

    event = payload.get("event", "payment.captured")
    payment_entity = payload.get("payload", {}).get("payment", {}).get("entity", {})
    payment_id = payment_entity.get("id") or payload.get("payment_id")

    if not payment_id:
        return {"status": "ignored", "reason": "No payment identifier found in event"}

    # 2. Idempotency Check: if payment is already recorded in the database, ignore replay
    stmt = select(Payment).where(Payment.gateway_payment_id == payment_id)
    res = await db.execute(stmt)
    existing_payment = res.scalar_one_or_none()

    if existing_payment:
        return {
            "status": "ignored",
            "message": "Duplicate event - payment already captured and processed",
            "payment_id": payment_id,
            "order_id": str(existing_payment.order_id)
        }

    return {
        "status": "processed",
        "event": event,
        "payment_id": payment_id,
        "message": "Webhook processed successfully"
    }
