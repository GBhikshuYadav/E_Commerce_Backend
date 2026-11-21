from fastapi import APIRouter, HTTPException

router = APIRouter()

PINCODES = {
    "400001": {"city": "Mumbai", "state": "Maharashtra", "delivery": "Tomorrow, 8 PM", "cod": True},
    "560001": {"city": "Bengaluru", "state": "Karnataka", "delivery": "Tomorrow, 6 PM", "cod": True},
    "110001": {"city": "New Delhi", "state": "Delhi", "delivery": "Tomorrow, 9 PM", "cod": True},
    "500001": {"city": "Hyderabad", "state": "Telangana", "delivery": "In 2 Days", "cod": True},
    "600001": {"city": "Chennai", "state": "Tamil Nadu", "delivery": "In 2 Days", "cod": True},
    "700001": {"city": "Kolkata", "state": "West Bengal", "delivery": "In 2 Days", "cod": False},
    "411001": {"city": "Pune", "state": "Maharashtra", "delivery": "Tomorrow, 7 PM", "cod": True},
}

@router.get("/pincode/{code}")
def check_pincode(code: str):
    clean = code.strip()
    if not (clean.isdigit() and len(clean) == 6):
        raise HTTPException(status_code=400, detail="PIN code must be exactly 6 numeric digits")
    
    if clean in PINCODES:
        info = PINCODES[clean]
        return {
            "pincode": clean,
            "deliverable": True,
            "city": info["city"],
            "state": info["state"],
            "delivery_timeline": info["delivery"],
            "cod_available": info["cod"]
        }
    
    return {
        "pincode": clean,
        "deliverable": True,
        "city": "Standard Delivery Zone",
        "state": "India",
        "delivery_timeline": "In 3-4 Days",
        "cod_available": True
    }
