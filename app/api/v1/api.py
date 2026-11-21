from fastapi import APIRouter, Depends
from app.api.v1.endpoints import (
    health,
    pincode,
    payments,
    auth,
    customers,
    catalog,
    vendor_catalog,
    vendor,
    cart,
    wishlist,
    checkout,
    orders,
    admin
)

api_router = APIRouter()
api_router.include_router(health.router, tags=["Health"])
api_router.include_router(pincode.router, tags=["Pincode"])
api_router.include_router(payments.router, tags=["Payments"])
api_router.include_router(auth.router, prefix="/auth", tags=["Auth & RBAC"])
api_router.include_router(customers.router, prefix="/customers", tags=["Customers & Addresses"])
api_router.include_router(catalog.router, tags=["Catalog & Search"])
api_router.include_router(vendor_catalog.router, prefix="/vendor", tags=["Vendor Catalog & Media"])
api_router.include_router(vendor.router, prefix="/vendor", tags=["Vendor Portal, Dashboard & Orders"])
api_router.include_router(cart.router, prefix="/cart", tags=["Cart"])
api_router.include_router(wishlist.router, prefix="/wishlist", tags=["Wishlist"])
api_router.include_router(checkout.router, tags=["Checkout & Payments"])
api_router.include_router(orders.router, prefix="/orders", tags=["Orders, Tracking & Returns"])
api_router.include_router(admin.router, prefix="/admin", tags=["Admin Portal, Moderation & Settlements"])

# Direct public store alias (/api/v1/store/{slug})
@api_router.get("/store/{slug}", tags=["Public Storefront"])
async def public_storefront_direct(slug: str, db = Depends(vendor.get_database)):
    return await vendor.get_public_storefront(slug, db)

