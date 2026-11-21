import jwt
from datetime import datetime, timedelta, timezone
from typing import Optional, Dict, Any
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from app.core.config import settings

security = HTTPBearer(auto_error=False)

def verify_supabase_jwt(credentials: Optional[HTTPAuthorizationCredentials] = Depends(security)) -> dict:
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials were not provided"
        )
    token = credentials.credentials
    # Development / Demo bypass for frontend mock sessions
    if token.startswith("mock_jwt_admin_"):
        return {
            "sub": "00000000-0000-0000-0000-000000000001",
            "email": "admin@shopsphere.in",
            "role": "admin",
            "user_metadata": {"role": "admin", "full_name": "Marketplace Administrator"}
        }
    if token.startswith("mock_jwt_google_"):
        return {
            "sub": "00000000-0000-0000-0000-000000000002",
            "email": "rajesh.sharma@example.com",
            "role": "vendor",
            "user_metadata": {"role": "vendor", "full_name": "Rajesh Sharma"}
        }
    if token.startswith("mock_jwt_phone_"):
        return {
            "sub": "00000000-0000-0000-0000-000000000003",
            "phone": "+919876543210",
            "role": "customer",
            "user_metadata": {"role": "customer", "full_name": "Valued Customer"}
        }

    try:
        # Supabase JWT signature verification
        payload = jwt.decode(
            token,
            settings.SUPABASE_JWT_SECRET,
            algorithms=["HS256"],
            options={"verify_aud": False}
        )
        return payload
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token has expired"
        )
    except jwt.PyJWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials"
        )

def get_optional_supabase_jwt(credentials: Optional[HTTPAuthorizationCredentials] = Depends(security)) -> Optional[dict]:
    if not credentials:
        return None
    token = credentials.credentials
    if token.startswith("mock_jwt_admin_"):
        return {
            "sub": "00000000-0000-0000-0000-000000000001",
            "email": "admin@shopsphere.in",
            "role": "admin",
            "user_metadata": {"role": "admin", "full_name": "Marketplace Administrator"}
        }
    if token.startswith("mock_jwt_google_"):
        return {
            "sub": "00000000-0000-0000-0000-000000000002",
            "email": "rajesh.sharma@example.com",
            "role": "vendor",
            "user_metadata": {"role": "vendor", "full_name": "Rajesh Sharma"}
        }
    if token.startswith("mock_jwt_phone_"):
        return {
            "sub": "00000000-0000-0000-0000-000000000003",
            "phone": "+919876543210",
            "role": "customer",
            "user_metadata": {"role": "customer", "full_name": "Valued Customer"}
        }
    try:
        return jwt.decode(
            token,
            settings.SUPABASE_JWT_SECRET,
            algorithms=["HS256"],
            options={"verify_aud": False}
        )
    except Exception:
        return None

def create_access_token(payload: Dict[str, Any], expires_delta: Optional[timedelta] = None) -> str:
    """Helper for testing and generating mock/integration tokens using the JWT secret."""
    to_encode = payload.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(hours=24)
    
    # Supabase standard fields if not provided
    if "exp" not in to_encode:
        to_encode["exp"] = expire
    if "aud" not in to_encode:
        to_encode["aud"] = "authenticated"
        
    return jwt.encode(to_encode, settings.SUPABASE_JWT_SECRET, algorithm="HS256")

