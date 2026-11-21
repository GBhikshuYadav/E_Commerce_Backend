import uuid
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field

class OrderItemDetail(BaseModel):
    id: str
    product_id: str
    variant_id: str
    title: str
    sku: str
    unit_price: float
    quantity: int
    item_total: float
    image_url: Optional[str] = None
    product_slug: Optional[str] = None
    is_returnable: bool = True
    is_reviewed: bool = False
    user_rating: Optional[int] = None

class VendorOrderDetail(BaseModel):
    id: str
    vendor_order_number: str
    vendor_id: str
    vendor_name: str
    subtotal: float
    fulfillment_status: str
    courier_name: Optional[str] = None
    tracking_number: Optional[str] = None
    items: List[OrderItemDetail]

class OrderListItem(BaseModel):
    id: str
    order_number: str
    total_amount: float
    subtotal: float
    shipping_fee: float
    discount_amount: float
    payment_status: str
    order_status: str
    shipping_address: Dict[str, Any]
    created_at: str
    vendor_orders: List[VendorOrderDetail]
    total_items_count: int
    is_cancellable: bool
    estimated_delivery: str

class OrderListResponse(BaseModel):
    orders: List[OrderListItem]
    total: int
    page: int
    limit: int
    total_pages: int

class TrackingStage(BaseModel):
    key: str
    title: str
    subtitle: str
    timestamp: Optional[str] = None
    is_completed: bool = False
    is_current: bool = False

class OrderTrackingResponse(BaseModel):
    order_id: str
    order_number: str
    order_status: str
    courier_name: str
    tracking_number: str
    current_stage_index: int
    stages: List[TrackingStage]
    shipping_address: Dict[str, Any]
    estimated_delivery: str
    latest_location: str
    items: List[OrderItemDetail]

class CancelOrderRequest(BaseModel):
    reason: Optional[str] = "Customer requested cancellation before shipment"

class ReturnItemRequest(BaseModel):
    reason: str
    quantity: int = Field(default=1, ge=1)
    condition_notes: Optional[str] = None
    image_urls: List[str] = Field(default_factory=list)

class ReviewItemRequest(BaseModel):
    rating: int = Field(..., ge=1, le=5)
    title: Optional[str] = None
    comment: Optional[str] = None
