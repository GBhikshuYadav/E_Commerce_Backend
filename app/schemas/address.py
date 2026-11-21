import re
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field, field_validator, ConfigDict

class CustomerAddressBase(BaseModel):
    recipient_name: str = Field(..., min_length=2, max_length=150, description="Full name of recipient")
    phone: str = Field(..., min_length=10, max_length=20, description="10-digit mobile number")
    house_flat: str = Field(..., min_length=1, max_length=150, description="House/Flat/Building details")
    street_area: str = Field(..., min_length=2, max_length=255, description="Street, Area or Colony")
    landmark: Optional[str] = Field(None, max_length=150, description="Nearby landmark")
    city: str = Field(..., min_length=2, max_length=100, description="City / District")
    state: str = Field(..., min_length=2, max_length=100, description="State / Union Territory")
    pin_code: str = Field(..., description="6-digit Indian PIN code")
    address_type: str = Field("HOME", description="HOME, WORK, or OTHER")
    is_default: bool = Field(False, description="Whether this is the default shipping address")

    @field_validator("pin_code")
    @classmethod
    def validate_pin_code(cls, v: str) -> str:
        clean_pin = v.strip()
        if not re.match(r"^[1-9][0-9]{5}$", clean_pin):
            raise ValueError("PIN code must be a valid 6-digit Indian postal code (e.g. 400001)")
        return clean_pin

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, v: str) -> str:
        clean_phone = re.sub(r"\D", "", v)
        if len(clean_phone) == 10:
            if not clean_phone[0] in "6789":
                raise ValueError("Indian mobile number must start with 6, 7, 8, or 9")
            return f"+91{clean_phone}"
        elif len(clean_phone) == 12 and clean_phone.startswith("91"):
            if not clean_phone[2] in "6789":
                raise ValueError("Indian mobile number must start with 6, 7, 8, or 9")
            return f"+{clean_phone}"
        elif len(clean_phone) >= 10:
            return v.strip()
        raise ValueError("Invalid phone number format. Provide a valid 10-digit mobile number")

class CustomerAddressCreate(CustomerAddressBase):
    pass

class CustomerAddressUpdate(BaseModel):
    recipient_name: Optional[str] = Field(None, min_length=2, max_length=150)
    phone: Optional[str] = Field(None, min_length=10, max_length=20)
    house_flat: Optional[str] = Field(None, min_length=1, max_length=150)
    street_area: Optional[str] = Field(None, min_length=2, max_length=255)
    landmark: Optional[str] = None
    city: Optional[str] = Field(None, min_length=2, max_length=100)
    state: Optional[str] = Field(None, min_length=2, max_length=100)
    pin_code: Optional[str] = None
    address_type: Optional[str] = None
    is_default: Optional[bool] = None

    @field_validator("pin_code")
    @classmethod
    def validate_pin_code(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        clean_pin = v.strip()
        if not re.match(r"^[1-9][0-9]{5}$", clean_pin):
            raise ValueError("PIN code must be a valid 6-digit Indian postal code (e.g. 400001)")
        return clean_pin

class CustomerAddressResponse(CustomerAddressBase):
    id: str
    customer_id: str
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
