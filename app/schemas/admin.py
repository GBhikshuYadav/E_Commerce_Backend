from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field

class AdminAuditLogItem(BaseModel):
    id: str
    admin_email: str
    action: str
    target: str
    details: Optional[str] = None
    timestamp: str

class AdminDashboardStats(BaseModel):
    gmv: float
    commission_revenue: float
    pending_vendors_count: int
    pending_products_count: int
    total_orders_count: int
    total_customers_count: int
    active_vendors_count: int
    suspended_vendors_count: int
    recent_audit_logs: List[AdminAuditLogItem] = Field(default_factory=list)

class AdminVendorDocumentItem(BaseModel):
    id: str
    document_type: str
    file_path: str
    verified: bool
    download_url: str

class AdminVendorDetail(BaseModel):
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
    created_at: str
    products_count: int = 0
    total_sales: float = 0.0
    documents: List[AdminVendorDocumentItem] = Field(default_factory=list)

class AdminVendorActionRequest(BaseModel):
    reason: Optional[str] = None

class AdminProductModerationItem(BaseModel):
    id: str
    vendor_id: str
    vendor_name: str
    title: str
    slug: str
    category_name: str
    status: str
    min_price: float
    max_price: float
    variants_count: int
    primary_image: Optional[str] = None
    rejection_reason: Optional[str] = None
    created_at: str

class AdminProductActionRequest(BaseModel):
    reason: Optional[str] = None

class AdminSettlementGenerateRequest(BaseModel):
    period_start: Optional[str] = None
    period_end: Optional[str] = None

class AdminSettlementMarkPaidRequest(BaseModel):
    transaction_reference: str = Field(..., min_length=4)

class AdminSettlementResponseItem(BaseModel):
    id: str
    vendor_id: str
    vendor_name: str
    store_slug: str
    settlement_reference: str
    period_start: str
    period_end: str
    gross_sales: float
    marketplace_commission: float
    deductions: float
    net_payable: float
    status: str
    payout_date: Optional[str] = None

class AdminRefundRequest(BaseModel):
    amount: Optional[float] = None
    reason: Optional[str] = "Customer refund requested by Admin"

class AdminCouponCreateRequest(BaseModel):
    code: str = Field(..., min_length=3, max_length=50)
    description: Optional[str] = None
    discount_type: str = Field(default="PERCENTAGE", description="PERCENTAGE or FIXED")
    discount_value: float = Field(..., gt=0)
    min_order_value: float = Field(default=0.0, ge=0)
    max_discount_amount: Optional[float] = None
    valid_until: str
    usage_limit: Optional[int] = None
    is_active: bool = True

class AdminCouponUpdateRequest(BaseModel):
    is_active: Optional[bool] = None
    valid_until: Optional[str] = None
    usage_limit: Optional[int] = None

class AdminCouponResponse(BaseModel):
    id: int
    code: str
    description: Optional[str] = None
    discount_type: str
    discount_value: float
    min_order_value: float
    max_discount_amount: Optional[float] = None
    used_count: int = 0
    usage_limit: Optional[int] = None
    valid_from: str
    valid_until: str
    is_active: bool
