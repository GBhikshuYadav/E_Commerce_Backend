from fastapi import Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.dependencies.auth import get_current_user_with_roles
from app.dependencies.db import get_database
from app.models.vendor import VendorMembership, Vendor, VendorStatusEnum

async def get_current_vendor(
    current_user: dict = Depends(get_current_user_with_roles),
    db: AsyncSession = Depends(get_database)
) -> Vendor:
    """
    Enforces strict multi-tenant isolation.
    Validates that the authenticated user is an active member of an APPROVED vendor store.
    """
    user_uuid = current_user.get("user_uuid")
    query = (
        select(Vendor)
        .join(VendorMembership, VendorMembership.vendor_id == Vendor.id)
        .where(VendorMembership.user_id == user_uuid)
    )
    result = await db.execute(query)
    vendor = result.scalars().first()

    if not vendor:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User is not associated with an authorized vendor store"
        )
    
    status_val = vendor.status.value if hasattr(vendor.status, "value") else str(vendor.status)
    if vendor.status != VendorStatusEnum.APPROVED:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Vendor store is {status_val}. Operational access is restricted."
        )
    return vendor

async def get_optional_user_vendor(
    current_user: dict = Depends(get_current_user_with_roles),
    db: AsyncSession = Depends(get_database)
) -> dict:
    """
    Returns user details along with any associated vendor (regardless of status: DRAFT, PENDING_REVIEW, APPROVED, REJECTED).
    """
    user_uuid = current_user.get("user_uuid")
    query = (
        select(Vendor)
        .join(VendorMembership, VendorMembership.vendor_id == Vendor.id)
        .where(VendorMembership.user_id == user_uuid)
    )
    result = await db.execute(query)
    vendor = result.scalars().first()
    return {
        "user": current_user,
        "vendor": vendor
    }
