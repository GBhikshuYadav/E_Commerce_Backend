import uuid
from typing import Dict, Any, List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
from sqlalchemy.orm import selectinload

from app.dependencies.db import get_database
from app.dependencies.auth import get_current_user_with_roles
from app.models.cart import Wishlist, WishlistItem, Cart, CartItem
from app.models.catalog import Product, ProductVariant, Inventory, ProductImage, Brand, Category
from app.schemas.wishlist import (
    WishlistToggleRequest,
    WishlistItemResponse,
    WishlistResponse,
    WishlistToggleResponse,
)

router = APIRouter()

@router.get("", response_model=WishlistResponse)
async def get_wishlist(
    current_user: Dict[str, Any] = Depends(get_current_user_with_roles),
    db: AsyncSession = Depends(get_database),
):
    """
    Retrieves all saved products in the authenticated user's wishlist.
    """
    user_uuid = current_user["user_uuid"]

    res_wishlist = await db.execute(
        select(Wishlist).where(Wishlist.customer_id == user_uuid)
    )
    wishlist = res_wishlist.scalar_one_or_none()
    if not wishlist:
        return WishlistResponse(items=[], total_items=0)

    stmt = (
        select(WishlistItem)
        .where(WishlistItem.wishlist_id == wishlist.id)
        .options(
            selectinload(WishlistItem.product).selectinload(Product.brand),
            selectinload(WishlistItem.product).selectinload(Product.category),
            selectinload(WishlistItem.product).selectinload(Product.images),
            selectinload(WishlistItem.product)
            .selectinload(Product.variants)
            .selectinload(ProductVariant.inventory),
        )
        .order_by(WishlistItem.added_at.desc())
    )
    res_items = await db.execute(stmt)
    raw_items = res_items.scalars().all()

    items: List[WishlistItemResponse] = []
    for w_item in raw_items:
        prod = w_item.product
        if not prod:
            continue

        variants = prod.variants or []
        first_variant = variants[0] if variants else None

        price = float(first_variant.selling_price) if first_variant else 0.0
        mrp = float(first_variant.mrp) if first_variant else price

        # Check stock across variants
        in_stock = any(
            (v.inventory and v.inventory.available_quantity > 0) for v in variants
        )

        # Primary image
        image_url = None
        if prod.images:
            primary = next((img.image_url for img in prod.images if img.is_primary), None)
            image_url = primary or prod.images[0].image_url

        items.append(
            WishlistItemResponse(
                id=w_item.id,
                product_id=prod.id,
                title=prod.title,
                slug=prod.slug,
                brand_name=prod.brand.name if prod.brand else None,
                category_name=prod.category.name if prod.category else None,
                price=price,
                mrp=mrp,
                rating=float(prod.rating) if hasattr(prod, "rating") and prod.rating else 4.5,
                review_count=int(prod.review_count) if hasattr(prod, "review_count") and prod.review_count else 0,
                image_url=image_url,
                in_stock=in_stock,
                default_variant_id=first_variant.id if first_variant else None,
                added_at=w_item.added_at,
            )
        )

    return WishlistResponse(items=items, total_items=len(items))


@router.post("/toggle", response_model=WishlistToggleResponse)
async def toggle_wishlist_item(
    body: WishlistToggleRequest,
    current_user: Dict[str, Any] = Depends(get_current_user_with_roles),
    db: AsyncSession = Depends(get_database),
):
    """
    Toggles a product ID in the user's wishlist (adds if absent, removes if present).
    """
    user_uuid = current_user["user_uuid"]

    # Verify product exists
    res_prod = await db.execute(select(Product).where(Product.id == body.product_id))
    product = res_prod.scalar_one_or_none()
    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Product not found",
        )

    # Get or create wishlist
    res_w = await db.execute(select(Wishlist).where(Wishlist.customer_id == user_uuid))
    wishlist = res_w.scalar_one_or_none()
    if not wishlist:
        wishlist = Wishlist(customer_id=user_uuid)
        db.add(wishlist)
        await db.commit()
        await db.refresh(wishlist)

    # Check if already in wishlist
    res_item = await db.execute(
        select(WishlistItem).where(
            and_(
                WishlistItem.wishlist_id == wishlist.id,
                WishlistItem.product_id == body.product_id,
            )
        )
    )
    existing_item = res_item.scalar_one_or_none()

    if existing_item:
        await db.delete(existing_item)
        await db.commit()
        return WishlistToggleResponse(
            in_wishlist=False,
            product_id=body.product_id,
            message="Product removed from wishlist",
        )
    else:
        new_item = WishlistItem(wishlist_id=wishlist.id, product_id=body.product_id)
        db.add(new_item)
        await db.commit()
        return WishlistToggleResponse(
            in_wishlist=True,
            product_id=body.product_id,
            message="Product added to wishlist",
        )


@router.post("/{product_id}/move-to-cart")
async def move_wishlist_to_cart(
    product_id: uuid.UUID,
    current_user: Dict[str, Any] = Depends(get_current_user_with_roles),
    db: AsyncSession = Depends(get_database),
):
    """
    Moves an item directly from wishlist to cart after verifying current inventory.
    """
    user_uuid = current_user["user_uuid"]

    # 1. Fetch product with variants and inventory
    stmt_prod = (
        select(Product)
        .where(Product.id == product_id)
        .options(
            selectinload(Product.variants).selectinload(ProductVariant.inventory)
        )
    )
    res_prod = await db.execute(stmt_prod)
    product = res_prod.scalar_one_or_none()
    if not product or not product.variants:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Product or variants not found",
        )

    # Pick first in-stock variant
    variant = next(
        (v for v in product.variants if v.inventory and v.inventory.available_quantity > 0),
        None,
    )
    if not variant:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Product is currently out of stock",
        )

    # 2. Get or create user's cart
    res_cart = await db.execute(select(Cart).where(Cart.customer_id == user_uuid))
    cart = res_cart.scalar_one_or_none()
    if not cart:
        cart = Cart(customer_id=user_uuid)
        db.add(cart)
        await db.commit()
        await db.refresh(cart)

    # 3. Add to cart
    res_cart_item = await db.execute(
        select(CartItem).where(
            and_(CartItem.cart_id == cart.id, CartItem.variant_id == variant.id)
        )
    )
    existing_cart_item = res_cart_item.scalar_one_or_none()
    if existing_cart_item:
        existing_cart_item.quantity += 1
    else:
        new_cart_item = CartItem(
            cart_id=cart.id, variant_id=variant.id, quantity=1
        )
        db.add(new_cart_item)

    # 4. Remove from wishlist
    res_wishlist = await db.execute(
        select(Wishlist).where(Wishlist.customer_id == user_uuid)
    )
    wishlist = res_wishlist.scalar_one_or_none()
    if wishlist:
        res_w_item = await db.execute(
            select(WishlistItem).where(
                and_(
                    WishlistItem.wishlist_id == wishlist.id,
                    WishlistItem.product_id == product_id,
                )
            )
        )
        w_item = res_w_item.scalar_one_or_none()
        if w_item:
            await db.delete(w_item)

    await db.commit()
    return {
        "success": True,
        "message": f"{product.title} moved to cart",
        "product_id": str(product_id),
        "variant_id": str(variant.id),
    }
