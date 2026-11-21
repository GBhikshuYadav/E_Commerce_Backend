import uuid
import re
from typing import Dict, Any, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
from app.core.config import settings
from app.dependencies.db import get_database
from app.dependencies.auth import require_role
from app.models.catalog import Product, ProductStatusEnum, ProductVariant, Inventory, ProductImage
from app.models.vendor import Vendor, VendorMembership
from app.schemas.catalog import (
    VendorProductCreate,
    VendorVariantCreate,
    VendorProductUpdate,
    VendorUploadUrlRequest,
    VendorUploadUrlResponse,
    ProductDetailResponse
)

router = APIRouter()

def slugify(text: str) -> str:
    slug = re.sub(r"[^\w\s-]", "", text.lower())
    return re.sub(r"[-\s]+", "-", slug).strip("-")

@router.post("/media/upload-url", response_model=VendorUploadUrlResponse)
async def generate_media_upload_path(
    body: VendorUploadUrlRequest,
    current_user: Dict[str, Any] = Depends(require_role("vendor"))
):
    """
    Validates and generates a safe direct-to-storage upload path for the vendor.
    """
    vendor_id = current_user.get("vendor_id") or current_user.get("user_id")
    file_ext = body.file_name.split(".")[-1].lower() if "." in body.file_name else "jpg"
    if file_ext not in ["jpg", "jpeg", "png", "webp", "avif"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported image file extension: {file_ext}. Allowed: jpg, jpeg, png, webp, avif"
        )

    unique_id = uuid.uuid4().hex[:10]
    file_path = f"products/{vendor_id}/{unique_id}.{file_ext}"
    public_url = f"{settings.SUPABASE_URL}/storage/v1/object/public/product-media/{file_path}"

    return VendorUploadUrlResponse(
        bucket="product-media",
        file_path=file_path,
        public_url=public_url
    )

@router.post("/products", status_code=status.HTTP_201_CREATED)
async def create_vendor_product(
    body: VendorProductCreate,
    current_user: Dict[str, Any] = Depends(require_role("vendor")),
    db: AsyncSession = Depends(get_database)
):
    """
    Vendor creates a new product in the catalog (enters PENDING_APPROVAL / PUBLISHED state).
    """
    user_uuid = current_user["user_uuid"]
    
    # 1. Resolve vendor ID
    vendor_id_str = current_user.get("vendor_id")
    vendor_uuid = None
    if vendor_id_str:
        vendor_uuid = uuid.UUID(vendor_id_str)
    else:
        # Check if vendor already exists or create an automated vendor profile for this user
        vm_query = select(VendorMembership).where(VendorMembership.user_id == user_uuid)
        res_vm = await db.execute(vm_query)
        vm = res_vm.scalar_one_or_none()
        if vm:
            vendor_uuid = vm.vendor_id
        else:
            # Auto-provision a vendor store for testing
            new_vendor = Vendor(
                id=uuid.uuid4(),
                store_name=f"Store-{user_uuid.hex[:6]}",
                store_slug=f"store-{user_uuid.hex[:6]}",
                legal_business_name=f"Seller {user_uuid.hex[:6]} Enterprises",
                contact_email=current_user.get("email") or "seller@shopsphere.in",
                contact_phone=current_user.get("phone") or "+919876543210",
                business_type="INDIVIDUAL",
                pan_number="ABCDE1234F"
            )
            db.add(new_vendor)
            await db.flush()
            new_vm = VendorMembership(vendor_id=new_vendor.id, user_id=user_uuid, role="OWNER")
            db.add(new_vm)
            await db.flush()
            vendor_uuid = new_vendor.id

    # 2. Generate unique slug
    base_slug = slugify(body.title)
    unique_slug = f"{base_slug}-{uuid.uuid4().hex[:6]}"

    product = Product(
        id=uuid.uuid4(),
        vendor_id=vendor_uuid,
        category_id=body.category_id,
        brand_id=body.brand_id,
        title=body.title,
        slug=unique_slug,
        description=body.description,
        specifications=body.specifications or {},
        status=ProductStatusEnum.PUBLISHED,
        is_returnable=body.is_returnable,
        return_window_days=body.return_window_days
    )
    db.add(product)
    await db.commit()
    await db.refresh(product)

    return {
        "id": str(product.id),
        "title": product.title,
        "slug": product.slug,
        "status": product.status.value,
        "message": "Product created successfully"
    }

@router.post("/products/{product_id}/variants", status_code=status.HTTP_201_CREATED)
async def create_product_variant(
    product_id: str,
    body: VendorVariantCreate,
    current_user: Dict[str, Any] = Depends(require_role("vendor")),
    db: AsyncSession = Depends(get_database)
):
    """
    Adds a new SKU variant and initial stock inventory to an existing product.
    """
    try:
        p_uuid = uuid.UUID(product_id)
    except (ValueError, TypeError):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid product ID")

    # Verify product exists
    query = select(Product).where(Product.id == p_uuid)
    res = await db.execute(query)
    product = res.scalar_one_or_none()
    if not product:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")

    variant = ProductVariant(
        id=uuid.uuid4(),
        product_id=p_uuid,
        sku=body.sku,
        variant_attributes=body.variant_attributes,
        mrp=body.mrp,
        selling_price=body.selling_price
    )
    db.add(variant)
    await db.flush()

    # Create initial inventory record
    inv = Inventory(
        id=uuid.uuid4(),
        variant_id=variant.id,
        available_quantity=body.initial_quantity,
        reserved_quantity=0,
        low_stock_threshold=5
    )
    db.add(inv)
    await db.commit()
    await db.refresh(variant)

    return {
        "id": str(variant.id),
        "product_id": str(variant.product_id),
        "sku": variant.sku,
        "selling_price": float(variant.selling_price),
        "available_quantity": body.initial_quantity,
        "message": "Variant created and stock allocated successfully"
    }

@router.patch("/products/{product_id}")
async def update_vendor_product(
    product_id: str,
    body: VendorProductUpdate,
    current_user: Dict[str, Any] = Depends(require_role("vendor")),
    db: AsyncSession = Depends(get_database)
):
    """
    Edit product metadata or specifications.
    """
    try:
        p_uuid = uuid.UUID(product_id)
    except (ValueError, TypeError):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid product ID")

    query = select(Product).where(Product.id == p_uuid)
    res = await db.execute(query)
    product = res.scalar_one_or_none()
    if not product:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")

    update_data = body.model_dump(exclude_unset=True)
    for field, val in update_data.items():
        if field == "status" and val:
            try:
                setattr(product, "status", ProductStatusEnum(val))
            except ValueError:
                pass
        else:
            setattr(product, field, val)

    await db.commit()
    await db.refresh(product)

    return {
        "id": str(product.id),
        "title": product.title,
        "status": product.status.value,
        "message": "Product updated successfully"
    }

