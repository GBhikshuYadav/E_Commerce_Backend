import uuid
from typing import List, Dict, Any, Optional
from fastapi import Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.core.security import verify_supabase_jwt, get_optional_supabase_jwt
from app.dependencies.db import get_database
from app.models.user import Profile, UserRole, Role
from app.models.vendor import VendorMembership

async def get_current_user_with_roles(
    payload: dict = Depends(verify_supabase_jwt),
    db: AsyncSession = Depends(get_database)
) -> Dict[str, Any]:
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

    # 1. Query user profile
    profile_query = select(Profile).where(Profile.id == user_uuid)
    res = await db.execute(profile_query)
    profile = res.scalar_one_or_none()

    # 2. Query associated roles from database
    roles_query = (
        select(Role.name)
        .join(UserRole, UserRole.role_id == Role.id)
        .where(UserRole.user_id == user_uuid)
    )
    res_roles = await db.execute(roles_query)
    db_roles = list(res_roles.scalars().all())

    # 3. Query vendor memberships
    vendor_query = select(VendorMembership).where(VendorMembership.user_id == user_uuid)
    res_vendor = await db.execute(vendor_query)
    vendor_membership = res_vendor.scalar_one_or_none()

    user_roles = list(db_roles) if db_roles else []
    
    # If user has a vendor membership, ensure 'vendor' role is present
    if vendor_membership and "vendor" not in user_roles:
        user_roles.append("vendor")

    # Check token claims (e.g. app_metadata or user_metadata) for direct role assignments
    token_role = (
        payload.get("user_metadata", {}).get("role")
        or payload.get("app_metadata", {}).get("role")
        or payload.get("role")
    )
    if token_role and token_role not in user_roles:
        user_roles.append(token_role)

    # If still no role, default to customer
    if not user_roles:
        user_roles = ["customer"]

    phone = payload.get("phone") or (profile.phone if profile else None)
    email = payload.get("email") or (profile.email if profile else None)
    full_name = (profile.full_name if profile else None) or payload.get("user_metadata", {}).get("full_name")
    avatar_url = (profile.avatar_url if profile else None) or payload.get("user_metadata", {}).get("avatar_url")

    return {
        "user_id": str(user_uuid),
        "user_uuid": user_uuid,
        "phone": phone,
        "email": email,
        "full_name": full_name,
        "avatar_url": avatar_url,
        "roles": user_roles,
        "vendor_id": str(vendor_membership.vendor_id) if vendor_membership else None,
        "vendor_role": vendor_membership.role if vendor_membership else None,
        "profile": profile
    }

def require_role(allowed_role: str):
    """Dependency that enforces role authorization (Admin is granted universal pass)."""
    async def role_checker(current_user: Dict[str, Any] = Depends(get_current_user_with_roles)):
        roles = current_user.get("roles", [])
        if allowed_role not in roles and "admin" not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied: requires {allowed_role} privileges"
            )
        return current_user
    return role_checker

async def get_optional_current_user(
    payload: Optional[dict] = Depends(get_optional_supabase_jwt),
    db: AsyncSession = Depends(get_database)
) -> Optional[Dict[str, Any]]:
    if not payload:
        return None
    user_id_str = payload.get("sub")
    if not user_id_str:
        return None
    try:
        user_uuid = uuid.UUID(str(user_id_str))
    except (ValueError, TypeError):
        return None

    profile_query = select(Profile).where(Profile.id == user_uuid)
    res = await db.execute(profile_query)
    profile = res.scalar_one_or_none()

    roles_query = (
        select(Role.name)
        .join(UserRole, UserRole.role_id == Role.id)
        .where(UserRole.user_id == user_uuid)
    )
    res_roles = await db.execute(roles_query)
    db_roles = list(res_roles.scalars().all())

    vendor_query = select(VendorMembership).where(VendorMembership.user_id == user_uuid)
    res_vendor = await db.execute(vendor_query)
    vendor_membership = res_vendor.scalar_one_or_none()

    user_roles = list(db_roles) if db_roles else []
    if vendor_membership and "vendor" not in user_roles:
        user_roles.append("vendor")

    token_role = (
        payload.get("user_metadata", {}).get("role")
        or payload.get("app_metadata", {}).get("role")
        or payload.get("role")
    )
    if token_role and token_role not in user_roles:
        user_roles.append(token_role)
    if not user_roles:
        user_roles.append("customer")

    email = (profile.email if profile else None) or payload.get("email")
    phone = (profile.phone if profile else None) or payload.get("phone")
    full_name = (profile.full_name if profile else None) or payload.get("user_metadata", {}).get("full_name")
    avatar_url = (profile.avatar_url if profile else None) or payload.get("user_metadata", {}).get("avatar_url")

    return {
        "user_id": str(user_uuid),
        "user_uuid": user_uuid,
        "phone": phone,
        "email": email,
        "full_name": full_name,
        "avatar_url": avatar_url,
        "roles": user_roles,
        "vendor_id": str(vendor_membership.vendor_id) if vendor_membership else None,
        "vendor_role": vendor_membership.role if vendor_membership else None,
        "profile": profile
    }

