import uuid
from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel

class WishlistToggleRequest(BaseModel):
    product_id: uuid.UUID

class WishlistItemResponse(BaseModel):
    id: uuid.UUID
    product_id: uuid.UUID
    title: str
    slug: str
    brand_name: Optional[str] = None
    category_name: Optional[str] = None
    price: float
    mrp: float
    rating: float
    review_count: int = 0
    image_url: Optional[str] = None
    in_stock: bool
    default_variant_id: Optional[uuid.UUID] = None
    added_at: datetime

class WishlistResponse(BaseModel):
    items: List[WishlistItemResponse]
    total_items: int

class WishlistToggleResponse(BaseModel):
    in_wishlist: bool
    product_id: uuid.UUID
    message: str
