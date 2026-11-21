import uuid
from typing import List, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete
from app.dependencies.db import get_database
from app.dependencies.auth import get_current_user_with_roles
from app.models.user import CustomerAddress
from app.schemas.address import (
    CustomerAddressCreate,
    CustomerAddressUpdate,
    CustomerAddressResponse
)

router = APIRouter()

@router.get("/me/addresses", response_model=List[CustomerAddressResponse])
async def list_customer_addresses(
    current_user: Dict[str, Any] = Depends(get_current_user_with_roles),
    db: AsyncSession = Depends(get_database)
):
    """
    List all saved shipping addresses for the currently authenticated customer,
    with default address sorted first.
    """
    user_uuid = current_user["user_uuid"]
    query = (
        select(CustomerAddress)
        .where(CustomerAddress.customer_id == user_uuid)
        .order_by(CustomerAddress.is_default.desc(), CustomerAddress.created_at.desc())
    )
    res = await db.execute(query)
    addresses = res.scalars().all()
    
    return [
        CustomerAddressResponse(
            id=str(addr.id),
            customer_id=str(addr.customer_id),
            recipient_name=addr.recipient_name,
            phone=addr.phone,
            house_flat=addr.house_flat,
            street_area=addr.street_area,
            landmark=addr.landmark,
            city=addr.city,
            state=addr.state,
            pin_code=addr.pin_code,
            address_type=addr.address_type,
            is_default=addr.is_default,
            created_at=addr.created_at,
            updated_at=addr.updated_at
        )
        for addr in addresses
    ]

@router.post("/me/addresses", response_model=CustomerAddressResponse, status_code=status.HTTP_201_CREATED)
async def create_customer_address(
    body: CustomerAddressCreate,
    current_user: Dict[str, Any] = Depends(get_current_user_with_roles),
    db: AsyncSession = Depends(get_database)
):
    """
    Add a new shipping address for the authenticated customer.
    Enforces 6-digit Indian PIN code validation and manages default address toggles.
    """
    user_uuid = current_user["user_uuid"]

    # Check if customer already has any address; if none, make this first one default automatically
    count_query = select(CustomerAddress.id).where(CustomerAddress.customer_id == user_uuid)
    res_count = await db.execute(count_query)
    has_existing = res_count.first() is not None

    should_be_default = body.is_default or not has_existing

    # If this address should be default, un-default existing addresses
    if should_be_default:
        await db.execute(
            update(CustomerAddress)
            .where(CustomerAddress.customer_id == user_uuid)
            .values(is_default=False)
        )

    new_address = CustomerAddress(
        id=uuid.uuid4(),
        customer_id=user_uuid,
        recipient_name=body.recipient_name,
        phone=body.phone,
        house_flat=body.house_flat,
        street_area=body.street_area,
        landmark=body.landmark,
        city=body.city,
        state=body.state,
        pin_code=body.pin_code,
        address_type=body.address_type or "HOME",
        is_default=should_be_default
    )

    db.add(new_address)
    await db.commit()
    await db.refresh(new_address)

    return CustomerAddressResponse(
        id=str(new_address.id),
        customer_id=str(new_address.customer_id),
        recipient_name=new_address.recipient_name,
        phone=new_address.phone,
        house_flat=new_address.house_flat,
        street_area=new_address.street_area,
        landmark=new_address.landmark,
        city=new_address.city,
        state=new_address.state,
        pin_code=new_address.pin_code,
        address_type=new_address.address_type,
        is_default=new_address.is_default,
        created_at=new_address.created_at,
        updated_at=new_address.updated_at
    )

@router.patch("/me/addresses/{address_id}", response_model=CustomerAddressResponse)
async def update_customer_address(
    address_id: str,
    body: CustomerAddressUpdate,
    current_user: Dict[str, Any] = Depends(get_current_user_with_roles),
    db: AsyncSession = Depends(get_database)
):
    """
    Edit an existing address or toggle default address status.
    """
    try:
        addr_uuid = uuid.UUID(address_id)
    except (ValueError, TypeError):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid address ID")

    user_uuid = current_user["user_uuid"]

    query = select(CustomerAddress).where(
        CustomerAddress.id == addr_uuid,
        CustomerAddress.customer_id == user_uuid
    )
    res = await db.execute(query)
    address = res.scalar_one_or_none()

    if not address:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Address not found")

    # If setting to default, clear default from others
    if body.is_default is True:
        await db.execute(
            update(CustomerAddress)
            .where(CustomerAddress.customer_id == user_uuid)
            .values(is_default=False)
        )
        address.is_default = True

    # Update provided fields
    update_data = body.model_dump(exclude_unset=True)
    for field, val in update_data.items():
        if field == "is_default" and body.is_default is True:
            continue
        setattr(address, field, val)

    await db.commit()
    await db.refresh(address)

    return CustomerAddressResponse(
        id=str(address.id),
        customer_id=str(address.customer_id),
        recipient_name=address.recipient_name,
        phone=address.phone,
        house_flat=address.house_flat,
        street_area=address.street_area,
        landmark=address.landmark,
        city=address.city,
        state=address.state,
        pin_code=address.pin_code,
        address_type=address.address_type,
        is_default=address.is_default,
        created_at=address.created_at,
        updated_at=address.updated_at
    )

@router.delete("/me/addresses/{address_id}", status_code=status.HTTP_200_OK)
async def delete_customer_address(
    address_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user_with_roles),
    db: AsyncSession = Depends(get_database)
):
    """
    Delete a saved customer shipping address.
    """
    try:
        addr_uuid = uuid.UUID(address_id)
    except (ValueError, TypeError):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid address ID")

    user_uuid = current_user["user_uuid"]

    query = select(CustomerAddress).where(
        CustomerAddress.id == addr_uuid,
        CustomerAddress.customer_id == user_uuid
    )
    res = await db.execute(query)
    address = res.scalar_one_or_none()

    if not address:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Address not found")

    was_default = address.is_default

    await db.delete(address)
    await db.commit()

    # If deleted address was default, promote the newest remaining address to default
    if was_default:
        next_addr_query = (
            select(CustomerAddress)
            .where(CustomerAddress.customer_id == user_uuid)
            .order_by(CustomerAddress.created_at.desc())
            .limit(1)
        )
        res_next = await db.execute(next_addr_query)
        next_addr = res_next.scalar_one_or_none()
        if next_addr:
            next_addr.is_default = True
            await db.commit()

    return {"status": "success", "message": "Address deleted successfully"}

