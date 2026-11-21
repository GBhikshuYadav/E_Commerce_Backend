import uuid
from typing import Optional, Dict, Any, List
from fastapi import APIRouter, Depends, HTTPException, Header, Response, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_, delete
from sqlalchemy.orm import selectinload

from app.dependencies.db import get_database
from app.dependencies.auth import get_optional_current_user
from app.models.cart import Cart, CartItem
from app.models.catalog import ProductVariant, Product, ProductImage, Inventory
from app.models.user import Profile
from app.models.vendor import Vendor
from app.services.checkout_service import CheckoutService
from app.schemas.cart import (
    CartItemAdd,
    CartItemUpdate,
    CartMergeRequest,
    CartItemResponse,
    VendorCartGroup,
    CartResponse,
)

router = APIRouter()

async def get_or_create_cart(
    db: AsyncSession,
    current_user: Optional[Dict[str, Any]],
    guest_token: Optional[str],
    response: Optional[Response] = None,
) -> Cart:
    is_sqlite = db.bind.dialect.name == "sqlite" if db.bind else False
    user_uuid = current_user.get("user_uuid") if current_user else None

    # In Postgres, foreign key to profiles is strictly enforced
    has_profile = False
    if user_uuid:
        if is_sqlite:
            has_profile = True
        else:
            res_p = await db.execute(select(Profile).where(Profile.id == user_uuid))
            has_profile = res_p.scalar_one_or_none() is not None

    if user_uuid and has_profile:
        res = await db.execute(select(Cart).where(Cart.customer_id == user_uuid))
        cart = res.scalar_one_or_none()
        if not cart:
            if guest_token:
                res_guest = await db.execute(select(Cart).where(Cart.guest_token == guest_token))
                guest_cart = res_guest.scalar_one_or_none()
                if guest_cart:
                    guest_cart.customer_id = user_uuid
                    await db.commit()
                    return guest_cart

            cart = Cart(id=uuid.uuid4(), customer_id=user_uuid)
            db.add(cart)
            await db.commit()
        return cart

    # Fallback to guest_token (or user-derived token if user has no Postgres profile)
    effective_guest_token = guest_token
    if not effective_guest_token and user_uuid:
        effective_guest_token = f"usr_{user_uuid}"

    if effective_guest_token:
        res = await db.execute(select(Cart).where(Cart.guest_token == effective_guest_token))
        cart = res.scalar_one_or_none()

    if not cart:
        new_token = effective_guest_token or str(uuid.uuid4())
        cart = Cart(id=uuid.uuid4(), guest_token=new_token)
        db.add(cart)
        await db.commit()
        if response:
            response.headers["X-Guest-Token"] = new_token

    return cart


async def build_cart_response(cart: Cart, db: AsyncSession) -> CartResponse:
    # Query items with variants, product, vendor, images, inventory
    stmt = (
        select(CartItem)
        .where(CartItem.cart_id == cart.id)
        .options(
            selectinload(CartItem.variant)
            .selectinload(ProductVariant.product)
            .selectinload(Product.vendor),
            selectinload(CartItem.variant)
            .selectinload(ProductVariant.product)
            .selectinload(Product.images),
            selectinload(CartItem.variant).selectinload(ProductVariant.images),
            selectinload(CartItem.variant).selectinload(ProductVariant.inventory),
        )
        .order_by(CartItem.added_at.desc())
    )
    res = await db.execute(stmt)
    raw_items = res.scalars().all()

    item_responses: List[CartItemResponse] = []
    vendor_groups_map: Dict[uuid.UUID, Dict[str, Any]] = {}

    for item in raw_items:
        variant = item.variant
        product = variant.product if variant else None
        vendor = product.vendor if product else None
        inventory = variant.inventory if variant else None

        vendor_id = vendor.id if vendor else uuid.uuid4()
        vendor_name = (vendor.store_name or vendor.legal_business_name) if vendor else "Independent Seller"

        unit_price = float(variant.selling_price) if variant else 0.0
        unit_mrp = float(variant.mrp) if variant else unit_price
        available_stock = inventory.available_quantity if inventory else 0
        is_in_stock = available_stock >= item.quantity and available_stock > 0

        # Choose best image
        image_url = None
        if variant and variant.images:
            image_url = variant.images[0].image_url
        elif product and product.images:
            primary = next((img.image_url for img in product.images if img.is_primary), None)
            image_url = primary or product.images[0].image_url

        line_subtotal = round(unit_price * item.quantity, 2)

        item_resp = CartItemResponse(
            id=item.id,
            variant_id=variant.id if variant else uuid.uuid4(),
            product_id=product.id if product else uuid.uuid4(),
            product_title=product.title if product else "Unknown Product",
            product_slug=product.slug if product else "",
            variant_attributes=variant.variant_attributes if variant else {},
            vendor_id=vendor_id,
            vendor_name=vendor_name,
            unit_price=unit_price,
            unit_mrp=unit_mrp,
            quantity=item.quantity,
            line_subtotal=line_subtotal,
            image_url=image_url,
            available_stock=available_stock,
            is_in_stock=is_in_stock,
        )
        item_responses.append(item_resp)

        # Accumulate vendor groups
        if vendor_id not in vendor_groups_map:
            vendor_groups_map[vendor_id] = {
                "vendor_id": vendor_id,
                "vendor_name": vendor_name,
                "items": [],
                "vendor_subtotal": 0.0,
            }
        vendor_groups_map[vendor_id]["items"].append(item_resp)
        vendor_groups_map[vendor_id]["vendor_subtotal"] = round(
            vendor_groups_map[vendor_id]["vendor_subtotal"] + line_subtotal, 2
        )

    vendor_groups = [
        VendorCartGroup(
            vendor_id=g["vendor_id"],
            vendor_name=g["vendor_name"],
            items=g["items"],
            vendor_subtotal=g["vendor_subtotal"],
        )
        for g in vendor_groups_map.values()
    ]

    items_count = sum(i.quantity for i in item_responses)
    items_subtotal = round(sum(i.line_subtotal for i in item_responses), 2)
    free_shipping_threshold = 499.0
    shipping_fee = 0.0 if (items_subtotal >= free_shipping_threshold or items_count == 0) else 40.0
    total_savings = round(
        sum((i.unit_mrp - i.unit_price) * i.quantity for i in item_responses), 2
    )
    estimated_total = round(items_subtotal + shipping_fee, 2)
    amount_needed_for_free_shipping = max(0.0, round(free_shipping_threshold - items_subtotal, 2))

    return CartResponse(
        id=cart.id,
        items=item_responses,
        vendor_groups=vendor_groups,
        items_count=items_count,
        items_subtotal=items_subtotal,
        shipping_fee=shipping_fee,
        total_savings=total_savings,
        estimated_total=estimated_total,
        free_shipping_threshold=free_shipping_threshold,
        amount_needed_for_free_shipping=amount_needed_for_free_shipping,
    )


@router.get("", response_model=CartResponse)
async def get_cart(
    response: Response,
    x_guest_token: Optional[str] = Header(None, alias="X-Guest-Token"),
    current_user: Optional[Dict[str, Any]] = Depends(get_optional_current_user),
    db: AsyncSession = Depends(get_database),
):
    """
    Returns the customer's cart (or guest cart via X-Guest-Token).
    Revalidates prices, calculates vendor groups, delivery fees, and savings.
    """
    cart = await get_or_create_cart(db, current_user, x_guest_token, response)
    return await build_cart_response(cart, db)


@router.post("/items", response_model=CartResponse)
async def add_cart_item(
    item_in: CartItemAdd,
    response: Response,
    x_guest_token: Optional[str] = Header(None, alias="X-Guest-Token"),
    current_user: Optional[Dict[str, Any]] = Depends(get_optional_current_user),
    db: AsyncSession = Depends(get_database),
):
    """
    Adds a product variant to the cart.
    Revalidates available inventory stock before adding.
    """
    cart = await get_or_create_cart(db, current_user, x_guest_token, response)

    # 1. Fetch variant and inventory (support matching either variant_id or product_id, sku, or shorthand)
    variant = await CheckoutService.resolve_variant(db, item_in.variant_id)
    if not variant:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Product variant not found",
        )
    # Ensure item_in.variant_id is the concrete variant id
    item_in.variant_id = variant.id

    available_stock = variant.inventory.available_quantity if variant.inventory else 0
    if available_stock <= 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Item is currently out of stock",
        )

    # 2. Check if item already exists in cart
    existing_stmt = select(CartItem).where(
        and_(CartItem.cart_id == cart.id, CartItem.variant_id == item_in.variant_id)
    )
    res_existing = await db.execute(existing_stmt)
    existing_item = res_existing.scalar_one_or_none()

    if existing_item:
        new_quantity = existing_item.quantity + item_in.quantity
        if new_quantity > available_stock:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot add {item_in.quantity} more. Current cart quantity is {existing_item.quantity} and only {available_stock} are available in stock.",
            )
        existing_item.quantity = new_quantity
    else:
        if item_in.quantity > available_stock:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Requested quantity ({item_in.quantity}) exceeds available stock ({available_stock})",
            )
        new_item = CartItem(
            cart_id=cart.id,
            variant_id=item_in.variant_id,
            quantity=item_in.quantity,
        )
        db.add(new_item)

    await db.commit()
    return await build_cart_response(cart, db)


@router.patch("/items/{item_id}", response_model=CartResponse)
async def update_cart_item(
    item_id: uuid.UUID,
    item_in: CartItemUpdate,
    response: Response,
    x_guest_token: Optional[str] = Header(None, alias="X-Guest-Token"),
    current_user: Optional[Dict[str, Any]] = Depends(get_optional_current_user),
    db: AsyncSession = Depends(get_database),
):
    """
    Updates the quantity of a line item in the cart.
    If quantity <= 0, deletes the item.
    """
    cart = await get_or_create_cart(db, current_user, x_guest_token, response)

    stmt = (
        select(CartItem)
        .where(and_(CartItem.id == item_id, CartItem.cart_id == cart.id))
        .options(
            selectinload(CartItem.variant).selectinload(ProductVariant.inventory),
        )
    )
    res = await db.execute(stmt)
    cart_item = res.scalar_one_or_none()
    if not cart_item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Cart item not found",
        )

    if item_in.quantity <= 0:
        await db.delete(cart_item)
    else:
        variant = cart_item.variant
        available_stock = variant.inventory.available_quantity if (variant and variant.inventory) else 0
        if item_in.quantity > available_stock:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Requested quantity ({item_in.quantity}) exceeds available stock ({available_stock})",
            )
        cart_item.quantity = item_in.quantity

    await db.commit()
    return await build_cart_response(cart, db)


@router.delete("/items/{item_id}", response_model=CartResponse)
async def delete_cart_item(
    item_id: uuid.UUID,
    response: Response,
    x_guest_token: Optional[str] = Header(None, alias="X-Guest-Token"),
    current_user: Optional[Dict[str, Any]] = Depends(get_optional_current_user),
    db: AsyncSession = Depends(get_database),
):
    """
    Removes a line item from the cart.
    """
    cart = await get_or_create_cart(db, current_user, x_guest_token, response)

    stmt = select(CartItem).where(and_(CartItem.id == item_id, CartItem.cart_id == cart.id))
    res = await db.execute(stmt)
    cart_item = res.scalar_one_or_none()
    if not cart_item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Cart item not found",
        )

    await db.delete(cart_item)
    await db.commit()
    return await build_cart_response(cart, db)


@router.post("/merge", response_model=CartResponse)
async def merge_guest_cart(
    body: CartMergeRequest,
    current_user: Optional[Dict[str, Any]] = Depends(get_optional_current_user),
    db: AsyncSession = Depends(get_database),
):
    """
    Merges temporary guest cart items into authenticated user's cart upon login.
    """
    if not current_user or not current_user.get("user_uuid"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required to merge cart",
        )

    # 1. Fetch user's cart
    user_cart = await get_or_create_cart(db, current_user, None)

    # 2. Fetch guest cart
    res_guest = await db.execute(
        select(Cart)
        .where(Cart.guest_token == body.guest_token)
        .options(
            selectinload(Cart.items)
            .selectinload(CartItem.variant)
            .selectinload(ProductVariant.inventory)
        )
    )
    guest_cart = res_guest.scalar_one_or_none()

    if guest_cart and guest_cart.items:
        # Fetch current user cart items map
        res_user_items = await db.execute(
            select(CartItem).where(CartItem.cart_id == user_cart.id)
        )
        user_items_map = {item.variant_id: item for item in res_user_items.scalars().all()}

        for g_item in guest_cart.items:
            variant = g_item.variant
            available_stock = (
                variant.inventory.available_quantity if (variant and variant.inventory) else 0
            )
            if available_stock <= 0:
                continue

            if g_item.variant_id in user_items_map:
                u_item = user_items_map[g_item.variant_id]
                u_item.quantity = min(u_item.quantity + g_item.quantity, available_stock)
            else:
                qty = min(g_item.quantity, available_stock)
                new_item = CartItem(
                    cart_id=user_cart.id,
                    variant_id=g_item.variant_id,
                    quantity=qty,
                )
                db.add(new_item)

        # Delete guest cart and items
        await db.delete(guest_cart)
        await db.commit()

    return await build_cart_response(user_cart, db)
