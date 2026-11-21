from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, ConfigDict

class CategoryBase(BaseModel):
    id: int
    name: str
    slug: str
    parent_id: Optional[int] = None
    image_url: Optional[str] = None
    display_order: int = 0
    model_config = ConfigDict(from_attributes=True)

class CategoryResponse(CategoryBase):
    children: List[CategoryBase] = Field(default_factory=list)

class BrandResponse(BaseModel):
    id: int
    name: str
    logo_url: Optional[str] = None
    model_config = ConfigDict(from_attributes=True)

class ProductImageResponse(BaseModel):
    id: str
    image_url: str
    is_primary: bool = False
    display_order: int = 0
    variant_id: Optional[str] = None
    model_config = ConfigDict(from_attributes=True)

class VariantResponse(BaseModel):
    id: str
    product_id: str
    sku: str
    variant_attributes: Dict[str, Any]
    mrp: float
    selling_price: float
    discount_percentage: int
    inventory_available: int
    in_stock: bool
    model_config = ConfigDict(from_attributes=True)

class ProductSummaryResponse(BaseModel):
    id: str
    title: str
    slug: str
    category_id: int
    category_name: str
    category_slug: Optional[str] = None
    brand_name: Optional[str] = None
    vendor_name: Optional[str] = None
    vendor_slug: Optional[str] = None
    rating: float = 4.5
    review_count: int = 0
    primary_image: str
    selling_price: float
    mrp: float
    discount_percentage: int
    in_stock: bool = True
    badge: Optional[str] = None
    model_config = ConfigDict(from_attributes=True)

class ProductListResponse(BaseModel):
    items: List[ProductSummaryResponse]
    total: int
    page: int
    limit: int
    total_pages: int

class BreadcrumbItem(BaseModel):
    name: str
    url: str

class ProductDetailResponse(BaseModel):
    id: str
    title: str
    slug: str
    description: Optional[str] = None
    specifications: Dict[str, Any] = Field(default_factory=dict)
    category_id: int
    category_name: str
    category_slug: str
    breadcrumbs: List[BreadcrumbItem]
    brand: Optional[BrandResponse] = None
    vendor: Optional[Dict[str, Any]] = None
    rating: float = 4.5
    review_count: int = 0
    is_returnable: bool = True
    return_window_days: int = 7
    images: List[ProductImageResponse]
    variants: List[VariantResponse]
    default_variant: Optional[VariantResponse] = None
    model_config = ConfigDict(from_attributes=True)

class SearchSuggestionResponse(BaseModel):
    query: str
    suggestions: List[str]

# --- Vendor Management Schemas ---
class VendorUploadUrlRequest(BaseModel):
    file_name: str
    content_type: str = "image/jpeg"

class VendorUploadUrlResponse(BaseModel):
    bucket: str
    file_path: str
    public_url: str

class VendorProductCreate(BaseModel):
    title: str = Field(..., min_length=3, max_length=255)
    category_id: int
    brand_id: Optional[int] = None
    description: Optional[str] = None
    specifications: Optional[Dict[str, Any]] = Field(default_factory=dict)
    is_returnable: bool = True
    return_window_days: int = 7

class VendorVariantCreate(BaseModel):
    sku: str = Field(..., min_length=3, max_length=100)
    variant_attributes: Dict[str, Any]
    mrp: float = Field(..., gt=0)
    selling_price: float = Field(..., gt=0)
    initial_quantity: int = Field(default=10, ge=0)

class VendorProductUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    category_id: Optional[int] = None
    brand_id: Optional[int] = None
    specifications: Optional[Dict[str, Any]] = None
    status: Optional[str] = None

