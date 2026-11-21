import uuid
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field

class CheckoutQuoteRequest(BaseModel):
    address_id: Optional[uuid.UUID] = None
    shipping_address: Optional[Dict[str, Any]] = None
    coupon_code: Optional[str] = None
    items: Optional[List[Dict[str, Any]]] = None

class CheckoutQuoteResponse(BaseModel):
    items: List[Dict[str, Any]]
    vendor_groups: List[Dict[str, Any]]
    items_count: int
    items_subtotal: float
    shipping_fee: float
    discount_amount: float
    coupon_applied: Optional[str] = None
    total_payable: float
    total_savings: float
    estimated_delivery: str = "Tomorrow by 2 PM"
    is_serviceable: bool = True

class CreatePaymentOrderRequest(BaseModel):
    shipping_address: Dict[str, Any]
    address_id: Optional[uuid.UUID] = None
    coupon_code: Optional[str] = None
    payment_method: str = Field(default="ONLINE", description="ONLINE (UPI, Card, NetBanking) or COD")
    items: Optional[List[Dict[str, Any]]] = None

class CreatePaymentOrderResponse(BaseModel):
    order_id: str
    amount: float
    amount_paise: int
    currency: str = "INR"
    key_id: str
    is_dummy: bool = True
    customer_name: Optional[str] = None
    customer_phone: Optional[str] = None
    customer_email: Optional[str] = None

class VerifyPaymentRequest(BaseModel):
    razorpay_order_id: str
    razorpay_payment_id: str
    razorpay_signature: str
    shipping_address: Dict[str, Any]
    coupon_code: Optional[str] = None
    payment_method: Optional[str] = "UPI"
    items: Optional[List[Dict[str, Any]]] = None

class OrderConfirmationResponse(BaseModel):
    order_id: uuid.UUID
    order_number: str
    total_amount: float
    subtotal: float
    shipping_fee: float
    discount_amount: float
    payment_status: str
    order_status: str
    vendor_orders_count: int
    items_count: int
    shipping_address: Dict[str, Any]
    payment_id: Optional[str] = None
    created_at: str
    estimated_delivery: str = "Tomorrow by 2 PM"
