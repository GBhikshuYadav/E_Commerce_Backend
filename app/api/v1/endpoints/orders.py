import uuid
import datetime
from datetime import timezone
from typing import Optional, Dict, Any, List
from fastapi import APIRouter, Depends, HTTPException, Header, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, or_, desc, update, delete
from sqlalchemy.orm import selectinload

from app.dependencies.db import get_database
from app.dependencies.auth import get_optional_current_user
from app.models.order import (
    Order,
    VendorOrder,
    OrderItem,
    Shipment,
    ShipmentTrackingEvent,
    Return,
    ReturnItem,
    Refund,
    OrderStatusEnum,
    VendorFulfillmentEnum,
    ReturnStatusEnum,
    RefundStatusEnum,
    PaymentStatusEnum,
)
from app.models.payment import Payment
from app.models.catalog import Inventory, Product, ProductVariant, ProductImage
from app.models.engagement import ProductReview
from app.models.vendor import Vendor
from app.schemas.orders import (
    OrderListResponse,
    OrderListItem,
    VendorOrderDetail,
    OrderItemDetail,
    OrderTrackingResponse,
    TrackingStage,
    CancelOrderRequest,
    ReturnItemRequest,
    ReviewItemRequest,
)

router = APIRouter()

def is_order_cancellable(order: Order) -> bool:
    if order.order_status in (OrderStatusEnum.CANCELLED, OrderStatusEnum.COMPLETED):
        return False
    for vo in order.vendor_orders:
        if vo.fulfillment_status in (
            VendorFulfillmentEnum.SHIPPED,
            VendorFulfillmentEnum.OUT_FOR_DELIVERY,
            VendorFulfillmentEnum.DELIVERED,
        ):
            return False
    return True

@router.get("", response_model=OrderListResponse)
async def list_customer_orders(
    year: Optional[str] = Query(None, description="Filter by year (e.g. 2026)"),
    filter_status: str = Query("all", description="all | not_yet_shipped | cancelled | buy_again"),
    q: Optional[str] = Query(None, description="Search keyword for title, order number"),
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=50),
    x_guest_token: Optional[str] = Header(None, alias="X-Guest-Token"),
    current_user: Optional[Dict[str, Any]] = Depends(get_optional_current_user),
    db: AsyncSession = Depends(get_database),
):
    """
    Returns filtered and paginated order history for the authenticated customer or demo session.
    """
    customer_id = current_user.get("user_uuid") if current_user else None

    stmt = (
        select(Order)
        .options(
            selectinload(Order.vendor_orders).selectinload(VendorOrder.items),
            selectinload(Order.vendor_orders).selectinload(VendorOrder.vendor),
        )
        .order_by(desc(Order.created_at))
    )

    # User isolation: If customer_id exists, match customer_id; otherwise show lifetime orders
    if customer_id:
        stmt = stmt.where(
            or_(
                Order.customer_id == customer_id,
                Order.customer_id == None  # Guest orders visible in session
            )
        )

    # 1. Year filter
    if year and year.isdigit():
        stmt = stmt.where(func.extract("year", Order.created_at) == int(year))

    # 2. Status filter
    if filter_status == "not_yet_shipped":
        stmt = stmt.where(
            Order.order_status.in_([OrderStatusEnum.CONFIRMED, OrderStatusEnum.PROCESSING])
        )
    elif filter_status == "cancelled":
        stmt = stmt.where(Order.order_status == OrderStatusEnum.CANCELLED)
    elif filter_status == "buy_again":
        stmt = stmt.where(
            Order.order_status.in_([OrderStatusEnum.CONFIRMED, OrderStatusEnum.COMPLETED])
        )

    # 3. Keyword Search filter
    if q and q.strip():
        search_term = f"%{q.strip()}%"
        stmt = stmt.where(Order.order_number.ilike(search_term))

    # Execute query
    res = await db.execute(stmt)
    all_orders = res.scalars().all()

    # In-memory post-filter for item titles if search term is on product title
    if q and q.strip():
        term = q.strip().lower()
        filtered = []
        for o in all_orders:
            match_order = term in o.order_number.lower()
            match_item = any(
                term in item.product_title_snapshot.lower()
                for vo in o.vendor_orders
                for item in vo.items
            )
            if match_order or match_item:
                filtered.append(o)
        all_orders = filtered

    total_count = len(all_orders)
    start_idx = (page - 1) * limit
    paged_orders = all_orders[start_idx : start_idx + limit]

    orders_list_items: List[OrderListItem] = []
    for o in paged_orders:
        vo_details: List[VendorOrderDetail] = []
        total_items = 0

        for vo in o.vendor_orders:
            vendor_name = (
                (vo.vendor.store_name or vo.vendor.legal_business_name)
                if vo.vendor
                else "Authorized Partner Seller"
            )
            items_details: List[OrderItemDetail] = []
            for item in vo.items:
                total_items += item.quantity
                items_details.append(
                    OrderItemDetail(
                        id=str(item.id),
                        product_id=str(item.product_id),
                        variant_id=str(item.variant_id),
                        title=item.product_title_snapshot,
                        sku=item.sku_snapshot,
                        unit_price=float(item.unit_price),
                        quantity=item.quantity,
                        item_total=float(item.item_total),
                        image_url=None,
                        product_slug=None,
                        is_returnable=o.order_status != OrderStatusEnum.CANCELLED,
                        is_reviewed=False,
                    )
                )

            vo_details.append(
                VendorOrderDetail(
                    id=str(vo.id),
                    vendor_order_number=vo.vendor_order_number,
                    vendor_id=str(vo.vendor_id),
                    vendor_name=vendor_name,
                    subtotal=float(vo.subtotal),
                    fulfillment_status=vo.fulfillment_status.value,
                    courier_name=vo.courier_name or "BlueDart Express",
                    tracking_number=vo.tracking_number or f"BLU{str(vo.id)[:8].upper()}IN",
                    items=items_details,
                )
            )

        orders_list_items.append(
            OrderListItem(
                id=str(o.id),
                order_number=o.order_number,
                total_amount=float(o.total_amount),
                subtotal=float(o.subtotal),
                shipping_fee=float(o.shipping_fee),
                discount_amount=float(o.discount_amount),
                payment_status=o.payment_status.value if hasattr(o.payment_status, "value") else str(o.payment_status),
                order_status=o.order_status.value,
                shipping_address=o.shipping_address_snapshot,
                created_at=o.created_at.isoformat() if o.created_at else datetime.datetime.now(timezone.utc).isoformat(),
                vendor_orders=vo_details,
                total_items_count=total_items,
                is_cancellable=is_order_cancellable(o),
                estimated_delivery="Tomorrow by 2:00 PM",
            )
        )

    total_pages = max(1, (total_count + limit - 1) // limit)
    return OrderListResponse(
        orders=orders_list_items,
        total=total_count,
        page=page,
        limit=limit,
        total_pages=total_pages,
    )


@router.get("/{id_or_number}", response_model=OrderListItem)
async def get_order_detail(
    id_or_number: str,
    current_user: Optional[Dict[str, Any]] = Depends(get_optional_current_user),
    db: AsyncSession = Depends(get_database),
):
    """
    Returns complete single order detail with vendor breakdown and line items.
    """
    stmt = (
        select(Order)
        .options(
            selectinload(Order.vendor_orders).selectinload(VendorOrder.items),
            selectinload(Order.vendor_orders).selectinload(VendorOrder.vendor),
        )
    )
    try:
        order_uuid = uuid.UUID(id_or_number)
        stmt = stmt.where(Order.id == order_uuid)
    except ValueError:
        stmt = stmt.where(Order.order_number == id_or_number)

    res = await db.execute(stmt)
    order = res.scalar_one_or_none()
    if not order:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order not found",
        )

    vo_details: List[VendorOrderDetail] = []
    total_items = 0

    for vo in order.vendor_orders:
        vendor_name = (
            (vo.vendor.store_name or vo.vendor.legal_business_name)
            if vo.vendor
            else "Authorized Partner Seller"
        )
        items_details: List[OrderItemDetail] = []
        for item in vo.items:
            total_items += item.quantity
            items_details.append(
                OrderItemDetail(
                    id=str(item.id),
                    product_id=str(item.product_id),
                    variant_id=str(item.variant_id),
                    title=item.product_title_snapshot,
                    sku=item.sku_snapshot,
                    unit_price=float(item.unit_price),
                    quantity=item.quantity,
                    item_total=float(item.item_total),
                    image_url=None,
                    product_slug=None,
                    is_returnable=order.order_status != OrderStatusEnum.CANCELLED,
                    is_reviewed=False,
                )
            )

        vo_details.append(
            VendorOrderDetail(
                id=str(vo.id),
                vendor_order_number=vo.vendor_order_number,
                vendor_id=str(vo.vendor_id),
                vendor_name=vendor_name,
                subtotal=float(vo.subtotal),
                fulfillment_status=vo.fulfillment_status.value,
                courier_name=vo.courier_name or "BlueDart Express",
                tracking_number=vo.tracking_number or f"BLU{str(vo.id)[:8].upper()}IN",
                items=items_details,
            )
        )

    return OrderListItem(
        id=str(order.id),
        order_number=order.order_number,
        total_amount=float(order.total_amount),
        subtotal=float(order.subtotal),
        shipping_fee=float(order.shipping_fee),
        discount_amount=float(order.discount_amount),
        payment_status=order.payment_status.value if hasattr(order.payment_status, "value") else str(order.payment_status),
        order_status=order.order_status.value,
        shipping_address=order.shipping_address_snapshot,
        created_at=order.created_at.isoformat() if order.created_at else datetime.datetime.now(timezone.utc).isoformat(),
        vendor_orders=vo_details,
        total_items_count=total_items,
        is_cancellable=is_order_cancellable(order),
        estimated_delivery="Tomorrow by 2:00 PM",
    )


@router.get("/{id_or_number}/tracking", response_model=OrderTrackingResponse)
async def get_order_tracking(
    id_or_number: str,
    db: AsyncSession = Depends(get_database),
):
    """
    Returns 7-Stage interactive tracking progress timeline.
    """
    stmt = (
        select(Order)
        .options(
            selectinload(Order.vendor_orders).selectinload(VendorOrder.items),
            selectinload(Order.vendor_orders).selectinload(VendorOrder.vendor),
        )
    )
    try:
        order_uuid = uuid.UUID(id_or_number)
        stmt = stmt.where(Order.id == order_uuid)
    except ValueError:
        stmt = stmt.where(Order.order_number == id_or_number)

    res = await db.execute(stmt)
    order = res.scalar_one_or_none()
    if not order:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order not found for tracking",
        )

    created_dt = order.created_at or datetime.datetime.now(timezone.utc)
    base_time_str = created_dt.strftime("%b %d, %I:%M %p")

    # Determine tracking stage index based on fulfillment status
    if order.order_status == OrderStatusEnum.CANCELLED:
        stages = [
            TrackingStage(key="placed", title="Order Placed", subtitle="Order was received", timestamp=base_time_str, is_completed=True, is_current=False),
            TrackingStage(key="cancelled", title="Order Cancelled", subtitle="Cancelled per customer request", timestamp="Today", is_completed=True, is_current=True),
        ]
        curr_idx = 1
        latest_loc = "Order Cancelled - Restocked at seller hub"
    else:
        # Standard 7-stage Amazon-grade timeline
        # 0: Placed, 1: Confirmed, 2: Processing, 3: Packed, 4: Shipped, 5: Out for Delivery, 6: Delivered
        curr_idx = 1 # Default confirmed
        for vo in order.vendor_orders:
            if vo.fulfillment_status == VendorFulfillmentEnum.DELIVERED:
                curr_idx = 6
            elif vo.fulfillment_status == VendorFulfillmentEnum.OUT_FOR_DELIVERY and curr_idx < 5:
                curr_idx = 5
            elif vo.fulfillment_status == VendorFulfillmentEnum.SHIPPED and curr_idx < 4:
                curr_idx = 4
            elif vo.fulfillment_status == VendorFulfillmentEnum.PACKED and curr_idx < 3:
                curr_idx = 3
            elif vo.fulfillment_status == VendorFulfillmentEnum.CONFIRMED and curr_idx < 2:
                curr_idx = 2

        stages = [
            TrackingStage(key="placed", title="Order Placed", subtitle="Payment verified & logged", timestamp=base_time_str, is_completed=curr_idx >= 0, is_current=curr_idx == 0),
            TrackingStage(key="confirmed", title="Confirmed", subtitle="Accepted by seller", timestamp="5 mins later", is_completed=curr_idx >= 1, is_current=curr_idx == 1),
            TrackingStage(key="processing", title="Processing", subtitle="Allocated at fulfillment hub", timestamp="2 hrs later", is_completed=curr_idx >= 2, is_current=curr_idx == 2),
            TrackingStage(key="packed", title="Packed", subtitle="Secure tamper-proof package sealed", timestamp="4 hrs later", is_completed=curr_idx >= 3, is_current=curr_idx == 3),
            TrackingStage(key="shipped", title="Shipped", subtitle="Handed to BlueDart Express partner", timestamp="6 hrs later", is_completed=curr_idx >= 4, is_current=curr_idx == 4),
            TrackingStage(key="out_for_delivery", title="Out for Delivery", subtitle="Courier executive dispatched to address", timestamp="Today 9:30 AM", is_completed=curr_idx >= 5, is_current=curr_idx == 5),
            TrackingStage(key="delivered", title="Delivered", subtitle="Package handed to recipient", timestamp="Expected Tomorrow 2:00 PM", is_completed=curr_idx >= 6, is_current=curr_idx == 6),
        ]
        latest_loc = "Bhiwandi Central Fulfillment Center, Mumbai (In Transit)" if curr_idx < 5 else "Local Delivery Hub, Bandra West"

    items_list: List[OrderItemDetail] = []
    for vo in order.vendor_orders:
        for i in vo.items:
            items_list.append(
                OrderItemDetail(
                    id=str(i.id),
                    product_id=str(i.product_id),
                    variant_id=str(i.variant_id),
                    title=i.product_title_snapshot,
                    sku=i.sku_snapshot,
                    unit_price=float(i.unit_price),
                    quantity=i.quantity,
                    item_total=float(i.item_total),
                )
            )

    first_vo = order.vendor_orders[0] if order.vendor_orders else None
    courier = first_vo.courier_name if first_vo and first_vo.courier_name else "BlueDart Express"
    track_no = first_vo.tracking_number if first_vo and first_vo.tracking_number else f"BLU{str(order.id)[:8].upper()}IN"

    return OrderTrackingResponse(
        order_id=str(order.id),
        order_number=order.order_number,
        order_status=order.order_status.value,
        courier_name=courier,
        tracking_number=track_no,
        current_stage_index=curr_idx,
        stages=stages,
        shipping_address=order.shipping_address_snapshot,
        estimated_delivery="Tomorrow by 2:00 PM",
        latest_location=latest_loc,
        items=items_list,
    )


@router.get("/{id_or_number}/invoice", response_model=Dict[str, Any])
async def get_order_invoice(
    id_or_number: str,
    db: AsyncSession = Depends(get_database),
):
    """
    Generates structured tax invoice details with GST breakdown, HSN codes, and seller info.
    """
    stmt = (
        select(Order)
        .options(
            selectinload(Order.vendor_orders).selectinload(VendorOrder.items),
            selectinload(Order.vendor_orders).selectinload(VendorOrder.vendor),
        )
    )
    try:
        order_uuid = uuid.UUID(id_or_number)
        stmt = stmt.where(Order.id == order_uuid)
    except ValueError:
        stmt = stmt.where(Order.order_number == id_or_number)

    res = await db.execute(stmt)
    order = res.scalar_one_or_none()
    if not order:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order not found for invoice generation",
        )

    # 18% GST calculation (9% CGST + 9% SGST)
    taxable_val = round(float(order.subtotal) / 1.18, 2)
    gst_total = round(float(order.subtotal) - taxable_val, 2)
    cgst = round(gst_total / 2.0, 2)
    sgst = round(gst_total / 2.0, 2)

    vendor_invoices = []
    for vo in order.vendor_orders:
        v = vo.vendor
        v_name = v.store_name if v else "Authorized Seller"
        v_legal = v.legal_business_name if v and v.legal_business_name else v_name
        v_gstin = v.gstin if v and v.gstin else "27AAACR1234Q1Z5"

        v_items = [
            {
                "description": item.product_title_snapshot,
                "sku": item.sku_snapshot,
                "hsn": "85171300",  # Default telecom/electronics HSN
                "quantity": item.quantity,
                "gross_amount": float(item.unit_price) * item.quantity,
                "taxable_value": round((float(item.unit_price) * item.quantity) / 1.18, 2),
                "cgst_rate": "9%",
                "sgst_rate": "9%",
                "total": float(item.item_total),
            }
            for item in vo.items
        ]
        vendor_invoices.append(
            {
                "vendor_name": v_name,
                "legal_business_name": v_legal,
                "gstin": v_gstin,
                "vendor_subtotal": float(vo.subtotal),
                "items": v_items,
            }
        )

    return {
        "invoice_number": f"INV-{order.order_number.replace('ORD-', '')}",
        "invoice_date": (order.created_at or datetime.datetime.now(timezone.utc)).strftime("%d-%b-%Y"),
        "order_number": order.order_number,
        "order_date": (order.created_at or datetime.datetime.now(timezone.utc)).strftime("%d-%b-%Y, %I:%M %p"),
        "marketplace": {
            "name": "ShopSphere India Retail Private Limited",
            "gstin": "27AABCS1429B1Z8",
            "pan": "AABCS1429B",
            "address": "Floor 12, Tower 4, World Trade Centre, Lower Parel, Mumbai, Maharashtra - 400013",
        },
        "shipping_address": order.shipping_address_snapshot,
        "billing_address": order.shipping_address_snapshot,
        "tax_summary": {
            "taxable_value": taxable_val,
            "cgst_amount": cgst,
            "sgst_amount": sgst,
            "total_tax": gst_total,
            "shipping_fee": float(order.shipping_fee),
            "discount_amount": float(order.discount_amount),
            "total_payable": float(order.total_amount),
        },
        "payment_status": order.payment_status.value if hasattr(order.payment_status, "value") else str(order.payment_status),
        "vendor_invoices": vendor_invoices,
    }


@router.post("/{id_or_number}/cancel", response_model=Dict[str, Any])
async def cancel_order(
    id_or_number: str,
    req: CancelOrderRequest,
    current_user: Optional[Dict[str, Any]] = Depends(get_optional_current_user),
    db: AsyncSession = Depends(get_database),
):
    """
    Cancels an order before it is marked SHIPPED. Restocks inventory and records refund.
    """
    stmt = (
        select(Order)
        .options(
            selectinload(Order.vendor_orders).selectinload(VendorOrder.items),
        )
    )
    try:
        order_uuid = uuid.UUID(id_or_number)
        stmt = stmt.where(Order.id == order_uuid)
    except ValueError:
        stmt = stmt.where(Order.order_number == id_or_number)

    res = await db.execute(stmt)
    order = res.scalar_one_or_none()
    if not order:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order not found for cancellation",
        )

    if not is_order_cancellable(order):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Order cannot be cancelled because one or more packages have already been dispatched or delivered. You may initiate a return upon delivery.",
        )

    # 1. Update order status
    order.order_status = OrderStatusEnum.CANCELLED

    # 2. Update child vendor orders and restock inventory
    for vo in order.vendor_orders:
        vo.fulfillment_status = VendorFulfillmentEnum.CANCELLED
        for item in vo.items:
            await db.execute(
                update(Inventory)
                .where(Inventory.variant_id == item.variant_id)
                .values(available_quantity=Inventory.available_quantity + item.quantity)
            )

    # 3. Create refund record
    refund = Refund(
        order_id=order.id,
        amount=order.total_amount,
        refund_gateway_reference=f"rfnd_mock_{uuid.uuid4().hex[:10]}",
        status=RefundStatusEnum.PROCESSED,
    )
    db.add(refund)

    await db.commit()

    return {
        "success": True,
        "message": f"Order {order.order_number} has been cancelled successfully. Refund of ₹{order.total_amount} processed.",
        "order_number": order.order_number,
        "order_status": order.order_status.value,
        "refund_amount": float(order.total_amount),
        "refund_id": str(refund.id),
    }


@router.post("/items/{item_id}/return", response_model=Dict[str, Any])
async def submit_return_request(
    item_id: str,
    req: ReturnItemRequest,
    current_user: Optional[Dict[str, Any]] = Depends(get_optional_current_user),
    db: AsyncSession = Depends(get_database),
):
    """
    Submits customer return request for an eligible order item within 7 days.
    """
    try:
        item_uuid = uuid.UUID(item_id)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid item ID format",
        )

    stmt = (
        select(OrderItem)
        .options(
            selectinload(OrderItem.vendor_order).selectinload(VendorOrder.parent_order)
        )
        .where(OrderItem.id == item_uuid)
    )
    res = await db.execute(stmt)
    order_item = res.scalar_one_or_none()
    if not order_item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order item not found for return",
        )

    vo = order_item.vendor_order
    parent_order = vo.parent_order

    if parent_order.order_status == OrderStatusEnum.CANCELLED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot return items from a cancelled order.",
        )

    # 7-day return policy enforcement
    now_dt = datetime.datetime.now(timezone.utc)
    created_at = parent_order.created_at
    if created_at:
        if created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=timezone.utc)
    else:
        created_at = now_dt

    if now_dt - created_at > datetime.timedelta(days=7):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The 7-day return window for this purchase has expired.",
        )

    # Create Return record
    customer_id = current_user.get("user_uuid") if current_user else parent_order.customer_id
    return_rec = Return(
        order_id=parent_order.id,
        vendor_order_id=vo.id,
        customer_id=customer_id,
        reason=req.reason,
        status=ReturnStatusEnum.REQUESTED,
    )
    db.add(return_rec)
    await db.flush()

    return_item = ReturnItem(
        return_id=return_rec.id,
        order_item_id=order_item.id,
        quantity=min(req.quantity, order_item.quantity),
        condition_notes=req.condition_notes,
    )
    db.add(return_item)
    await db.commit()

    return {
        "success": True,
        "return_id": str(return_rec.id),
        "status": return_rec.status.value,
        "message": f"Return requested for '{order_item.product_title_snapshot}'. Doorstep pickup scheduled within 48 hours.",
        "estimated_pickup": "Tomorrow between 10:00 AM - 1:00 PM",
    }


@router.post("/items/{item_id}/reviews", response_model=Dict[str, Any])
async def submit_item_review(
    item_id: str,
    req: ReviewItemRequest,
    current_user: Optional[Dict[str, Any]] = Depends(get_optional_current_user),
    db: AsyncSession = Depends(get_database),
):
    """
    Submits a verified buyer star rating (1-5) and review for a purchased product item.
    """
    try:
        item_uuid = uuid.UUID(item_id)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid item ID format",
        )

    stmt = (
        select(OrderItem)
        .options(
            selectinload(OrderItem.vendor_order).selectinload(VendorOrder.parent_order)
        )
        .where(OrderItem.id == item_uuid)
    )
    res = await db.execute(stmt)
    order_item = res.scalar_one_or_none()
    if not order_item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order item not found for review",
        )

    customer_id = (
        current_user.get("user_uuid")
        if current_user
        else order_item.vendor_order.parent_order.customer_id
    )

    # In mock demo or guest orders, assign a deterministic customer UUID if not present
    if not customer_id:
        customer_id = uuid.UUID("00000000-0000-0000-0000-000000000001")

    # Check for existing review
    res_existing = await db.execute(
        select(ProductReview).where(
            and_(
                ProductReview.product_id == order_item.product_id,
                ProductReview.customer_id == customer_id,
            )
        )
    )
    existing_review = res_existing.scalar_one_or_none()

    if existing_review:
        existing_review.rating = req.rating
        existing_review.title = req.title
        existing_review.comment = req.comment
        existing_review.is_verified_purchase = True
        await db.commit()
        review_id = existing_review.id
    else:
        review = ProductReview(
            product_id=order_item.product_id,
            customer_id=customer_id,
            rating=req.rating,
            title=req.title,
            comment=req.comment,
            is_verified_purchase=True,
        )
        db.add(review)
        await db.commit()
        review_id = review.id

    return {
        "success": True,
        "review_id": str(review_id),
        "message": f"Thank you! Your verified purchase review ({req.rating} stars) for '{order_item.product_title_snapshot}' has been published.",
        "product_id": str(order_item.product_id),
        "rating": req.rating,
    }
