import uuid
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field

class CartItemAdd(BaseModel):
    variant_id: Any
    quantity: int = Field(default=1, ge=1)

class CartItemUpdate(BaseModel):
    quantity: int = Field(..., ge=0)

class CartMergeRequest(BaseModel):
    guest_token: str

class CartItemResponse(BaseModel):
    id: uuid.UUID
    variant_id: uuid.UUID
    product_id: uuid.UUID
    product_title: str
    product_slug: str
    variant_attributes: Dict[str, Any]
    vendor_id: uuid.UUID
    vendor_name: str
    unit_price: float
    unit_mrp: float
    quantity: int
    line_subtotal: float
    image_url: Optional[str] = None
    available_stock: int
    is_in_stock: bool

class VendorCartGroup(BaseModel):
    vendor_id: uuid.UUID
    vendor_name: str
    items: List[CartItemResponse]
    vendor_subtotal: float

class CartResponse(BaseModel):
    id: uuid.UUID
    items: List[CartItemResponse]
    vendor_groups: List[VendorCartGroup]
    items_count: int
    items_subtotal: float
    shipping_fee: float
    total_savings: float
    estimated_total: float
    free_shipping_threshold: float = 499.0
    amount_needed_for_free_shipping: float = 0.0
