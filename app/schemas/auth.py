from typing import Optional, List
from pydantic import BaseModel, Field

class UserProfileResponse(BaseModel):
    user_id: str
    phone: Optional[str] = None
    email: Optional[str] = None
    full_name: Optional[str] = None
    avatar_url: Optional[str] = None
    roles: List[str] = Field(default_factory=lambda: ["customer"])
    active_role: Optional[str] = "customer"
    vendor_id: Optional[str] = None
    vendor_role: Optional[str] = None

class SyncProfileRequest(BaseModel):
    full_name: Optional[str] = None
    avatar_url: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None

class SwitchRoleRequest(BaseModel):
    role: str = Field(..., description="Role to switch to: customer, vendor, or admin")

class SyncProfileResponse(BaseModel):
    user: UserProfileResponse
    message: str

