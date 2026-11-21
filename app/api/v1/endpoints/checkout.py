import uuid
from typing import Optional, Dict, Any, List
from fastapi import APIRouter, Depends, HTTPException, Header, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.dependencies.db import get_database
from app.dependencies.auth import get_optional_current_user
from app.models.order import Order, VendorOrder, OrderItem
from app.models.payment import Payment
from app.models.user import CustomerAddress
from app.services.checkout_service import CheckoutService
from app.schemas.checkout import (
    CheckoutQuoteRequest,
    CheckoutQuoteResponse,
    CreatePaymentOrderRequest,
    CreatePaymentOrderResponse,
    VerifyPaymentRequest,
    OrderConfirmationResponse,
)

router = APIRouter()

@router.post("/checkout/quote", response_model=CheckoutQuoteResponse)
async def get_checkout_quote(
    body: CheckoutQuoteRequest,
    x_guest_token: Optional[str] = Header(None, alias="X-Guest-Token"),
    current_user: Optional[Dict[str, Any]] = Depends(get_optional_current_user),
    db: AsyncSession = Depends(get_database),
):
    """
    Revalidates cart items, stock levels, vendor groupings, calculates delivery fees,
    savings, and applies promotional coupons.
    """
    customer_id = current_user.get("user_uuid") if current_user else None

    # Resolve address if address_id provided
    shipping_address = body.shipping_address or {}
    if body.address_id and customer_id:
        res_addr = await db.execute(
            select(CustomerAddress).where(
                CustomerAddress.id == body.address_id,
                CustomerAddress.customer_id == customer_id,
            )
        )
        addr = res_addr.scalar_one_or_none()
        if addr:
            shipping_address = {
                "recipient_name": addr.recipient_name,
                "phone": addr.phone,
                "house_flat": addr.house_flat,
                "street_area": addr.street_area,
                "landmark": addr.landmark,
                "city": addr.city,
                "state": addr.state,
                "pin_code": addr.pin_code,
                "address_type": addr.address_type,
            }

    _, items_list, vendor_groups = await CheckoutService.get_cart_items_with_revalidation(
        db, customer_id, x_guest_token, request_items=body.items
    )

    items_subtotal = round(sum(i["line_total"] for i in items_list), 2)
    discount, applied_code = CheckoutService.calculate_coupon_discount(
        body.coupon_code, items_subtotal
    )
    shipping_fee = 0.0 if items_subtotal >= 499.0 else 40.0
    total_payable = max(0.0, round(items_subtotal - discount + shipping_fee, 2))
    total_savings = round(
        sum((i["mrp"] - i["price"]) * i["quantity"] for i in items_list) + discount, 2
    )

    vendor_groups_resp = [
        {
            "vendor_id": str(v_id),
            "vendor_name": v_items[0]["vendor_name"],
            "subtotal": round(sum(i["line_total"] for i in v_items), 2),
            "items_count": sum(i["quantity"] for i in v_items),
        }
        for v_id, v_items in vendor_groups.items()
    ]

    return CheckoutQuoteResponse(
        items=items_list,
        vendor_groups=vendor_groups_resp,
        items_count=sum(i["quantity"] for i in items_list),
        items_subtotal=items_subtotal,
        shipping_fee=shipping_fee,
        discount_amount=discount,
        coupon_applied=applied_code,
        total_payable=total_payable,
        total_savings=total_savings,
        estimated_delivery="Tomorrow by 2 PM",
        is_serviceable=True,
    )


@router.post("/payments/create", response_model=CreatePaymentOrderResponse)
async def create_payment_order(
    body: CreatePaymentOrderRequest,
    x_guest_token: Optional[str] = Header(None, alias="X-Guest-Token"),
    current_user: Optional[Dict[str, Any]] = Depends(get_optional_current_user),
    db: AsyncSession = Depends(get_database),
):
    """
    Atomically reserves inventory for 15 minutes and creates a Razorpay / Dummy order.
    """
    customer_id = current_user.get("user_uuid") if current_user else None

    # Resolve address if address_id provided
    shipping_address = body.shipping_address or {}
    if body.address_id and customer_id:
        res_addr = await db.execute(
            select(CustomerAddress).where(
                CustomerAddress.id == body.address_id,
                CustomerAddress.customer_id == customer_id,
            )
        )
        addr = res_addr.scalar_one_or_none()
        if addr:
            shipping_address = {
                "recipient_name": addr.recipient_name,
                "phone": addr.phone,
                "house_flat": addr.house_flat,
                "street_area": addr.street_area,
                "landmark": addr.landmark,
                "city": addr.city,
                "state": addr.state,
                "pin_code": addr.pin_code,
                "address_type": addr.address_type,
            }

    rzp_data = await CheckoutService.create_payment_order(
        db,
        customer_id,
        x_guest_token,
        shipping_address,
        body.coupon_code,
        body.payment_method,
        request_items=body.items,
    )

    return CreatePaymentOrderResponse(**rzp_data)


@router.post("/payments/verify", response_model=OrderConfirmationResponse)
async def verify_payment_and_split_order(
    body: VerifyPaymentRequest,
    x_guest_token: Optional[str] = Header(None, alias="X-Guest-Token"),
    current_user: Optional[Dict[str, Any]] = Depends(get_optional_current_user),
    db: AsyncSession = Depends(get_database),
):
    """
    Verifies HMAC signature, completes atomic inventory deduction, splits parent order
    into isolated vendor orders, creates payment ledger entry, and clears cart.
    """
    # 1. Verify signature
    is_valid = CheckoutService.verify_payment_signature(
        body.razorpay_order_id, body.razorpay_payment_id, body.razorpay_signature
    )
    if not is_valid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid payment gateway signature verification failed",
        )

    customer_id = current_user.get("user_uuid") if current_user else None

    # 2. Split order and create records in transactional commit
    parent_order = await CheckoutService.split_and_create_orders(
        db=db,
        customer_id=customer_id,
        guest_token=x_guest_token,
        shipping_address=body.shipping_address,
        coupon_code=body.coupon_code,
        payment_id=body.razorpay_payment_id,
        gateway_order_id=body.razorpay_order_id,
        signature=body.razorpay_signature,
        payment_method=body.payment_method or "UPI",
        request_items=body.items,
    )

    # Count vendor orders and items
    res_vo = await db.execute(
        select(VendorOrder)
        .where(VendorOrder.parent_order_id == parent_order.id)
        .options(selectinload(VendorOrder.items))
    )
    v_orders = res_vo.scalars().all()
    items_count = sum(len(vo.items) for vo in v_orders)

    return OrderConfirmationResponse(
        order_id=parent_order.id,
        order_number=parent_order.order_number,
        total_amount=float(parent_order.total_amount),
        subtotal=float(parent_order.subtotal),
        shipping_fee=float(parent_order.shipping_fee),
        discount_amount=float(parent_order.discount_amount),
        payment_status=parent_order.payment_status.value if hasattr(parent_order.payment_status, "value") else str(parent_order.payment_status),
        order_status=parent_order.order_status.value,
        vendor_orders_count=len(v_orders),
        items_count=items_count,
        shipping_address=parent_order.shipping_address_snapshot,
        payment_id=body.razorpay_payment_id,
        created_at=parent_order.created_at.isoformat(),
        estimated_delivery="Tomorrow by 2 PM",
    )


@router.post("/payments/cod", response_model=OrderConfirmationResponse)
async def checkout_cod(
    body: CreatePaymentOrderRequest,
    x_guest_token: Optional[str] = Header(None, alias="X-Guest-Token"),
    current_user: Optional[Dict[str, Any]] = Depends(get_optional_current_user),
    db: AsyncSession = Depends(get_database),
):
    """
    Cash on Delivery flow: creates confirmed order with payment status PENDING.
    """
    customer_id = current_user.get("user_uuid") if current_user else None
    dummy_payment_id = f"cod_{uuid.uuid4().hex[:10]}"
    dummy_order_id = f"order_cod_{uuid.uuid4().hex[:10]}"

    parent_order = await CheckoutService.split_and_create_orders(
        db=db,
        customer_id=customer_id,
        guest_token=x_guest_token,
        shipping_address=body.shipping_address,
        coupon_code=body.coupon_code,
        payment_id=dummy_payment_id,
        gateway_order_id=dummy_order_id,
        signature="COD_VERIFIED",
        payment_method="COD",
        request_items=body.items,
    )

    res_vo = await db.execute(
        select(VendorOrder)
        .where(VendorOrder.parent_order_id == parent_order.id)
        .options(selectinload(VendorOrder.items))
    )
    v_orders = res_vo.scalars().all()
    items_count = sum(len(vo.items) for vo in v_orders)

    return OrderConfirmationResponse(
        order_id=parent_order.id,
        order_number=parent_order.order_number,
        total_amount=float(parent_order.total_amount),
        subtotal=float(parent_order.subtotal),
        shipping_fee=float(parent_order.shipping_fee),
        discount_amount=float(parent_order.discount_amount),
        payment_status=parent_order.payment_status.value if hasattr(parent_order.payment_status, "value") else str(parent_order.payment_status),
        order_status=parent_order.order_status.value,
        vendor_orders_count=len(v_orders),
        items_count=items_count,
        shipping_address=parent_order.shipping_address_snapshot,
        payment_id=dummy_payment_id,
        created_at=parent_order.created_at.isoformat(),
        estimated_delivery="Tomorrow by 2 PM",
    )


@router.get("/orders/{order_id_or_number}", response_model=Dict[str, Any])
async def get_order_details(
    order_id_or_number: str,
    db: AsyncSession = Depends(get_database),
):
    """
    Retrieves confirmed order details with child vendor orders and line items.
    """
    stmt = (
        select(Order)
        .options(
            selectinload(Order.vendor_orders).selectinload(VendorOrder.items),
            selectinload(Order.vendor_orders).selectinload(VendorOrder.vendor),
        )
    )
    try:
        order_uuid = uuid.UUID(order_id_or_number)
        stmt = stmt.where(Order.id == order_uuid)
    except ValueError:
        stmt = stmt.where(Order.order_number == order_id_or_number)

    res = await db.execute(stmt)
    order = res.scalar_one_or_none()
    if not order:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order not found",
        )

    vendor_orders_data = []
    for vo in order.vendor_orders:
        vendor_name = (
            (vo.vendor.store_name or vo.vendor.legal_business_name)
            if vo.vendor
            else "Partner Seller"
        )
        items_data = [
            {
                "id": str(i.id),
                "title": i.product_title_snapshot,
                "sku": i.sku_snapshot,
                "unit_price": float(i.unit_price),
                "quantity": i.quantity,
                "item_total": float(i.item_total),
            }
            for i in vo.items
        ]
        vendor_orders_data.append(
            {
                "vendor_order_id": str(vo.id),
                "vendor_order_number": vo.vendor_order_number,
                "vendor_name": vendor_name,
                "subtotal": float(vo.subtotal),
                "commission_amount": float(vo.commission_amount),
                "fulfillment_status": vo.fulfillment_status.value,
                "items": items_data,
            }
        )

    return {
        "order_id": str(order.id),
        "order_number": order.order_number,
        "subtotal": float(order.subtotal),
        "discount_amount": float(order.discount_amount),
        "shipping_fee": float(order.shipping_fee),
        "total_amount": float(order.total_amount),
        "payment_status": order.payment_status.value if hasattr(order.payment_status, "value") else str(order.payment_status),
        "order_status": order.order_status.value,
        "shipping_address": order.shipping_address_snapshot,
        "created_at": order.created_at.isoformat(),
        "estimated_delivery": "Tomorrow by 2 PM",
        "vendor_orders": vendor_orders_data,
    }
