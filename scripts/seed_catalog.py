import sys
import os
import uuid
import asyncio
from pathlib import Path

# Add backend directory to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.core.database import AsyncSessionLocal
from app.models.catalog import Product, ProductVariant, ProductImage, Category, Brand, Inventory, ProductStatusEnum
from app.models.vendor import Vendor, VendorStatusEnum

PRODUCTS_SEED_DATA = [
    {
        "title": "Apple iPhone 15 Pro (128 GB) - Natural Titanium",
        "slug": "apple-iphone-15-pro-128gb-natural-titanium",
        "category_slug": "mobiles",
        "brand_name": "Apple",
        "vendor_name": "Apple Authorized Reseller India",
        "vendor_slug": "apple-india",
        "description": "iPhone 15 Pro features a strong and light aerospace-grade titanium design with textured matte-glass back. Dynamic Island bubbles up alerts and Live Activities. 48MP Main camera for super-high-resolution photos with 3x Telephoto lens.",
        "specifications": {
            "Brand": "Apple",
            "Model Name": "iPhone 15 Pro",
            "Operating System": "iOS 17",
            "Cellular Technology": "5G",
            "Screen Size": "6.1 Inches Super Retina XDR",
            "Processor": "A17 Pro chip with 6-core GPU"
        },
        "variants": [
            {
                "sku": "IPHONE15PRO-NAT-128",
                "attributes": {"color": "Natural Titanium", "storage": "128 GB"},
                "mrp": 134900.0,
                "selling_price": 127990.0,
                "quantity": 25
            },
            {
                "sku": "IPHONE15PRO-BLK-256",
                "attributes": {"color": "Black Titanium", "storage": "256 GB"},
                "mrp": 144900.0,
                "selling_price": 137990.0,
                "quantity": 18
            }
        ],
        "images": [
            "https://images.unsplash.com/photo-1695048133142-1a20484d2569?auto=format&fit=crop&w=1000&q=80",
            "https://images.unsplash.com/photo-1510557880182-3d4d3cba35a5?auto=format&fit=crop&w=1000&q=80",
            "https://images.unsplash.com/photo-1592750475338-74b7b21085ab?auto=format&fit=crop&w=1000&q=80"
        ]
    },
    {
        "title": "Samsung Galaxy S24 Ultra 5G (Titanium Gray, 12GB RAM, 256GB Storage)",
        "slug": "samsung-galaxy-s24-ultra-5g-titanium-gray",
        "category_slug": "mobiles",
        "brand_name": "Samsung",
        "vendor_name": "Samsung Plaza Direct",
        "vendor_slug": "samsung-plaza",
        "description": "Meet Galaxy S24 Ultra, the ultimate form of Galaxy Ultra with a new titanium exterior and a 17.25cm flat display. It is an absolute marvel of design. 200MP camera meets AI-powered Photo Assist.",
        "specifications": {
            "Brand": "Samsung",
            "Model Name": "Galaxy S24 Ultra",
            "Display": "6.8 inch Dynamic AMOLED 2X 120Hz",
            "Camera": "200MP + 50MP + 12MP + 10MP Quad Camera",
            "Battery": "5000 mAh All-Day Battery"
        },
        "variants": [
            {
                "sku": "SAMS24U-GRAY-256",
                "attributes": {"color": "Titanium Gray", "storage": "256 GB"},
                "mrp": 134999.0,
                "selling_price": 119999.0,
                "quantity": 30
            }
        ],
        "images": [
            "https://images.unsplash.com/photo-1610945415295-d9bbf067e59c?auto=format&fit=crop&w=1000&q=80",
            "https://images.unsplash.com/photo-1598327105666-5b89351aff97?auto=format&fit=crop&w=1000&q=80"
        ]
    },
    {
        "title": "Sony WH-1000XM5 Wireless Industry Leading Noise Canceling Headphones",
        "slug": "sony-wh-1000xm5-wireless-anc-headphones",
        "category_slug": "electronics",
        "brand_name": "Sony",
        "vendor_name": "Sony World India",
        "vendor_slug": "sony-world",
        "description": "Two processors and eight microphones for unprecedented noise cancellation. Superb sound quality with specially designed 30mm driver unit. Up to 30-hour battery life with quick charging.",
        "specifications": {
            "Brand": "Sony",
            "Noise Cancellation": "Dual Processor Auto NC Optimizer",
            "Battery Life": "30 Hours Playback",
            "Charging": "3 Min Quick Charge gives 3 Hours Playback"
        },
        "variants": [
            {
                "sku": "SONY-XM5-BLK",
                "attributes": {"color": "Midnight Black"},
                "mrp": 34990.0,
                "selling_price": 26990.0,
                "quantity": 40
            },
            {
                "sku": "SONY-XM5-SLV",
                "attributes": {"color": "Platinum Silver"},
                "mrp": 34990.0,
                "selling_price": 26990.0,
                "quantity": 25
            }
        ],
        "images": [
            "https://images.unsplash.com/photo-1505740420928-5e560c06d30e?auto=format&fit=crop&w=1000&q=80",
            "https://images.unsplash.com/photo-1546435770-a3e426bf472b?auto=format&fit=crop&w=1000&q=80"
        ]
    },
    {
        "title": "Philips Digital Touch Air Fryer HD9252/90 (4.1 Litre, Rapid Air Technology)",
        "slug": "philips-digital-touch-air-fryer-4l",
        "category_slug": "home-kitchen",
        "brand_name": "Philips",
        "vendor_name": "Home Appliances Hub",
        "vendor_slug": "home-appliances-hub",
        "description": "Healthy cooking with Rapid Air Technology. Fry with up to 90% less fat. Touch screen with 7 presets including frozen snacks, fresh fries, meat, fish, chicken drumsticks, cake and even grilled veggies.",
        "specifications": {
            "Capacity": "4.1 Litres",
            "Power": "1400 Watts",
            "Technology": "Rapid Air Technology",
            "Warranty": "2 Years Global Warranty"
        },
        "variants": [
            {
                "sku": "PHILIPS-AF-9252",
                "attributes": {"color": "Black", "capacity": "4.1 L"},
                "mrp": 11995.0,
                "selling_price": 7999.0,
                "quantity": 50
            }
        ],
        "images": [
            "https://images.unsplash.com/photo-1585515320310-259814833e62?auto=format&fit=crop&w=1000&q=80"
        ]
    },
    {
        "title": "Titan Neo Analog Dial Quartz Men's Stainless Steel Watch",
        "slug": "titan-neo-analog-dial-quartz-mens-watch",
        "category_slug": "jewellery-watches",
        "brand_name": "Titan",
        "vendor_name": "Titan Company Official",
        "vendor_slug": "titan-official",
        "description": "Classic contemporary styling from Titan. Water resistant up to 50 meters with precision mineral glass and durable stainless steel links.",
        "specifications": {
            "Brand": "Titan",
            "Movement": "Quartz",
            "Band Material": "Stainless Steel",
            "Water Resistance": "50 Meters"
        },
        "variants": [
            {
                "sku": "TITAN-NEO-1733",
                "attributes": {"color": "Silver / Blue Dial"},
                "mrp": 6495.0,
                "selling_price": 4295.0,
                "quantity": 35
            }
        ],
        "images": [
            "https://images.unsplash.com/photo-1524805444758-089113d48a6d?auto=format&fit=crop&w=1000&q=80"
        ]
    }
]

async def seed_data(session: AsyncSession):
    # Ensure Brands
    brand_map = {}
    for p in PRODUCTS_SEED_DATA:
        b_name = p["brand_name"]
        if b_name not in brand_map:
            res = await session.execute(select(Brand).where(Brand.name == b_name))
            b = res.scalar_one_or_none()
            if not b:
                b = Brand(name=b_name)
                session.add(b)
                await session.flush()
            brand_map[b_name] = b.id

    # Ensure Vendors
    vendor_map = {}
    for p in PRODUCTS_SEED_DATA:
        v_slug = p["vendor_slug"]
        if v_slug not in vendor_map:
            res = await session.execute(select(Vendor).where(Vendor.store_slug == v_slug))
            v = res.scalar_one_or_none()
            if not v:
                v = Vendor(
                    id=uuid.uuid4(),
                    store_name=p["vendor_name"],
                    store_slug=v_slug,
                    legal_business_name=f"{p['vendor_name']} Pvt Ltd",
                    contact_email=f"{v_slug}@shopsphere.in",
                    contact_phone="+919876543210",
                    business_type="PRIVATE_LIMITED",
                    pan_number="AAACB1234D",
                    status=VendorStatusEnum.APPROVED
                )
                session.add(v)
                await session.flush()
            vendor_map[v_slug] = v.id

    # Ensure Products
    for p in PRODUCTS_SEED_DATA:
        res = await session.execute(select(Product).where(Product.slug == p["slug"]))
        existing = res.scalar_one_or_none()
        if existing:
            continue

        # Get category ID
        cat_res = await session.execute(select(Category.id).where(Category.slug == p["category_slug"]))
        cat_id = cat_res.scalar_one_or_none() or 1

        product = Product(
            id=uuid.uuid4(),
            vendor_id=vendor_map[p["vendor_slug"]],
            category_id=cat_id,
            brand_id=brand_map[p["brand_name"]],
            title=p["title"],
            slug=p["slug"],
            description=p["description"],
            specifications=p["specifications"],
            status=ProductStatusEnum.PUBLISHED,
            is_returnable=True,
            return_window_days=7
        )
        session.add(product)
        await session.flush()

        # Add Variants & Inventory
        for v_data in p["variants"]:
            variant = ProductVariant(
                id=uuid.uuid4(),
                product_id=product.id,
                sku=v_data["sku"],
                variant_attributes=v_data["attributes"],
                mrp=v_data["mrp"],
                selling_price=v_data["selling_price"]
            )
            session.add(variant)
            await session.flush()

            inv = Inventory(
                id=uuid.uuid4(),
                variant_id=variant.id,
                available_quantity=v_data["quantity"],
                reserved_quantity=0,
                low_stock_threshold=5
            )
            session.add(inv)

        # Add Images
        for idx, img_url in enumerate(p["images"]):
            img = ProductImage(
                id=uuid.uuid4(),
                product_id=product.id,
                image_url=img_url,
                is_primary=(idx == 0),
                display_order=idx
            )
            session.add(img)

    await session.commit()
    print("Catalog seeded successfully!")

async def main():
    async with AsyncSessionLocal() as session:
        await seed_data(session)

if __name__ == "__main__":
    asyncio.run(main())

