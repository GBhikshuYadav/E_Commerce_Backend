import re
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, field_validator

GSTIN_REGEX = r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}$"

class VendorDocumentUpload(BaseModel):
    document_type: str = Field(..., description="GST_CERTIFICATE, PAN_CARD, BANK_CHEQUE")
    file_path: str

class VendorApplyRequest(BaseModel):
    store_name: str = Field(..., min_length=2, max_length=150)
    legal_business_name: str = Field(..., min_length=2, max_length=200)
    business_type: str = Field(default="PROPRIETORSHIP")
    gstin: Optional[str] = None
    pan_number: str = Field(..., min_length=10, max_length=15)
    contact_email: str = Field(..., min_length=5, max_length=255)
    contact_phone: str = Field(..., min_length=10, max_length=20)
    description: Optional[str] = None
    address_line1: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    postal_code: Optional[str] = None
    documents: List[VendorDocumentUpload] = Field(default_factory=list)

    @field_validator("gstin")
    @classmethod
    def validate_gstin(cls, v: Optional[str]):
        if v and not re.match(GSTIN_REGEX, v.strip().upper()):
            raise ValueError(f"Invalid GSTIN format: '{v}'. Must match standard Indian GSTIN syntax.")
        return v.strip().upper() if v else None

class VendorApplyResponse(BaseModel):
    vendor_id: str
    store_name: str
    store_slug: str
    status: str
    message: str

class VendorProfileResponse(BaseModel):
    id: str
    store_name: str
    store_slug: str
    legal_business_name: str
    business_type: str
    contact_email: str
    contact_phone: str
    gstin: Optional[str] = None
    pan_number: str
    description: Optional[str] = None
    store_logo_url: Optional[str] = None
    store_banner_url: Optional[str] = None
    status: str
    rejection_reason: Optional[str] = None
    commission_rate: float = 10.0
    created_at: str
    documents: List[Dict[str, Any]] = Field(default_factory=list)

class VendorProfileUpdate(BaseModel):
    description: Optional[str] = None
    store_logo_url: Optional[str] = None
    store_banner_url: Optional[str] = None
    contact_email: Optional[str] = None
    contact_phone: Optional[str] = None

class VendorInventoryAdjustRequest(BaseModel):
    available_quantity: int = Field(..., ge=0)
    low_stock_threshold: Optional[int] = Field(default=5, ge=0)
    reason: Optional[str] = "Manual vendor adjustment"

class VendorInventoryLogItem(BaseModel):
    id: str
    variant_id: str
    sku: str
    product_title: str
    change_quantity: int
    resulting_quantity: int
    reason: str
    reference_id: Optional[str] = None
    created_at: str

class VendorOrderStatusUpdateRequest(BaseModel):
    status: str = Field(..., description="PACKED, SHIPPED, DELIVERED")
    courier_name: Optional[str] = None
    tracking_number: Optional[str] = None

class VendorOrderItemResponse(BaseModel):
    id: str
    product_id: str
    variant_id: str
    title: str
    sku: str
    quantity: int
    unit_price: float
    item_total: float
    image_url: Optional[str] = None

class VendorOrderResponse(BaseModel):
    id: str
    parent_order_id: str
    order_number: str
    vendor_order_number: str
    subtotal: float
    commission_rate: float
    commission_amount: float
    net_vendor_payout: float
    fulfillment_status: str
    courier_name: Optional[str] = None
    tracking_number: Optional[str] = None
    created_at: str
    shipping_address: Optional[Dict[str, Any]] = None
    items: List[VendorOrderItemResponse]

class VendorKPIStats(BaseModel):
    gross_sales_30d: float
    gross_sales_change_pct: float
    net_earnings: float
    pending_orders_count: int
    low_stock_variants_count: int
    total_products_count: int

class VendorRevenueChartPoint(BaseModel):
    date: str
    sales: float
    orders: int

class VendorEarningsResponse(BaseModel):
    kpis: VendorKPIStats
    revenue_chart: List[VendorRevenueChartPoint]
    gross_sales: float
    marketplace_commission: float
    deductions: float
    net_payable: float

class VendorSettlementItem(BaseModel):
    id: str
    settlement_reference: str
    period_start: str
    period_end: str
    gross_sales: float
    marketplace_commission: float
    deductions: float
    net_payable: float
    status: str
    payout_date: Optional[str] = None

class PublicStoreResponse(BaseModel):
    id: str
    store_name: str
    store_slug: str
    description: Optional[str] = None
    store_logo_url: Optional[str] = None
    store_banner_url: Optional[str] = None
    contact_email: Optional[str] = None
    contact_phone: Optional[str] = None
    rating: float = 4.8
    reviews_count: int = 128
    total_products: int = 0
    products: List[Dict[str, Any]] = Field(default_factory=list)
