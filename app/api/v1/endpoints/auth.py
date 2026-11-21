import uuid
from typing import Dict, Any
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from app.core.security import verify_supabase_jwt
from app.dependencies.db import get_database
from app.dependencies.auth import get_current_user_with_roles, require_role
from app.models.user import Profile, Role, UserRole
from app.models.vendor import VendorMembership
from app.schemas.auth import (
    UserProfileResponse,
    SyncProfileRequest,
    SyncProfileResponse,
    SwitchRoleRequest
)

router = APIRouter()

@router.get("/me", response_model=UserProfileResponse)
async def get_my_profile(
    current_user: Dict[str, Any] = Depends(get_current_user_with_roles)
):
    """
    Returns current authenticated user's profile, resolved roles, and vendor memberships.
    """
    roles = current_user.get("roles", ["customer"])
    active_role = roles[0] if roles else "customer"
    return UserProfileResponse(
        user_id=current_user["user_id"],
        phone=current_user.get("phone"),
        email=current_user.get("email"),
        full_name=current_user.get("full_name"),
        avatar_url=current_user.get("avatar_url"),
        roles=roles,
        active_role=active_role,
        vendor_id=current_user.get("vendor_id"),
        vendor_role=current_user.get("vendor_role")
    )

@router.post("/sync-profile", response_model=SyncProfileResponse)
async def sync_profile(
    body: SyncProfileRequest,
    payload: dict = Depends(verify_supabase_jwt),
    db: AsyncSession = Depends(get_database)
):
    """
    Provisions or updates a profile record in PostgreSQL upon Supabase Auth sign-in / verification.
    Ensures default 'customer' role is assigned in user_roles.
    """
    user_id_str = payload.get("sub")
    if not user_id_str:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token payload is missing subject identifier ('sub')"
        )

    try:
        user_uuid = uuid.UUID(str(user_id_str))
    except (ValueError, TypeError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid user ID in token payload"
        )

    phone = body.phone or payload.get("phone")
    email = body.email or payload.get("email")
    full_name = body.full_name or payload.get("user_metadata", {}).get("full_name")
    avatar_url = body.avatar_url or payload.get("user_metadata", {}).get("avatar_url")

    # 1. Fetch or provision profile
    profile_query = select(Profile).where(Profile.id == user_uuid)
    res = await db.execute(profile_query)
    profile = res.scalar_one_or_none()

    try:
        if profile is None:
            profile = Profile(
                id=user_uuid,
                phone=phone,
                email=email,
                full_name=full_name,
                avatar_url=avatar_url
            )
            db.add(profile)
            await db.flush()
        else:
            if phone:
                profile.phone = phone
            if email:
                profile.email = email
            if full_name:
                profile.full_name = full_name
            if avatar_url:
                profile.avatar_url = avatar_url
            await db.flush()

        # 2. Ensure customer role is assigned
        user_role_query = (
            select(UserRole)
            .where(UserRole.user_id == user_uuid)
        )
        res_user_roles = await db.execute(user_role_query)
        existing_user_roles = res_user_roles.scalars().all()

        if not existing_user_roles:
            customer_role_query = select(Role).where(Role.name == "customer")
            res_cust = await db.execute(customer_role_query)
            cust_role = res_cust.scalar_one_or_none()
            if cust_role:
                new_ur = UserRole(user_id=user_uuid, role_id=cust_role.id)
                db.add(new_ur)
                await db.flush()

        await db.commit()
    except IntegrityError:
        await db.rollback()
        # In test environments or existing duplicate entries, re-fetch profile
        profile_query = select(Profile).where(Profile.id == user_uuid)
        res = await db.execute(profile_query)
        profile = res.scalar_one_or_none()

    # Query resolved roles
    roles_query = (
        select(Role.name)
        .join(UserRole, UserRole.role_id == Role.id)
        .where(UserRole.user_id == user_uuid)
    )
    res_roles = await db.execute(roles_query)
    roles = list(res_roles.scalars().all())

    # Check vendor membership
    vendor_query = select(VendorMembership).where(VendorMembership.user_id == user_uuid)
    res_vendor = await db.execute(vendor_query)
    vm = res_vendor.scalar_one_or_none()

    resolved_roles = list(roles) if roles else []
    if vm and "vendor" not in resolved_roles:
        resolved_roles.append("vendor")
    if not resolved_roles:
        resolved_roles = ["customer"]

    profile_resp = UserProfileResponse(
        user_id=str(user_uuid),
        phone=profile.phone if profile else phone,
        email=profile.email if profile else email,
        full_name=profile.full_name if profile else full_name,
        avatar_url=profile.avatar_url if profile else avatar_url,
        roles=resolved_roles,
        active_role=resolved_roles[0],
        vendor_id=str(vm.vendor_id) if vm else None,
        vendor_role=vm.role if vm else None
    )

    return SyncProfileResponse(
        user=profile_resp,
        message="Profile synchronized successfully"
    )

@router.post("/switch-role", response_model=UserProfileResponse)
async def switch_role(
    body: SwitchRoleRequest,
    current_user: Dict[str, Any] = Depends(get_current_user_with_roles)
):
    """
    Validates and switches active role workspace (e.g. from customer to vendor or admin).
    """
    target_role = body.role.lower().strip()
    available_roles = current_user.get("roles", [])

    # Admin has universal role-switching access
    if "admin" not in available_roles and target_role not in available_roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"User is not authorized for role '{target_role}'. Available roles: {available_roles}"
        )

    return UserProfileResponse(
        user_id=current_user["user_id"],
        phone=current_user.get("phone"),
        email=current_user.get("email"),
        full_name=current_user.get("full_name"),
        avatar_url=current_user.get("avatar_url"),
        roles=available_roles,
        active_role=target_role,
        vendor_id=current_user.get("vendor_id"),
        vendor_role=current_user.get("vendor_role")
    )

@router.get("/vendor/dashboard-check")
async def vendor_dashboard_check(
    current_user: Dict[str, Any] = Depends(require_role("vendor"))
):
    """Test endpoint to verify vendor privileges."""
    return {
        "status": "authorized",
        "role": "vendor",
        "user_id": current_user["user_id"],
        "vendor_id": current_user.get("vendor_id"),
        "message": "Access granted to Vendor Dashboard"
    }

@router.get("/admin/dashboard-check")
async def admin_dashboard_check(
    current_user: Dict[str, Any] = Depends(require_role("admin"))
):
    """Test endpoint to verify admin privileges."""
    return {
        "status": "authorized",
        "role": "admin",
        "user_id": current_user["user_id"],
        "message": "Access granted to Admin Dashboard"
    }

