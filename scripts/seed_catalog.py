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
        "title": "Apple iPhone 15 Pro Max 256GB - Natural Titanium",
        "slug": "apple-iphone-15-pro-max-256gb-natural-titanium",
        "category_slug": "mobiles",
        "brand_name": "Apple",
        "vendor_name": "Apple Authorized Reseller India",
        "vendor_slug": "apple-india",
        "description": "iPhone 15 Pro Max features a strong and light aerospace-grade titanium design with textured matte-glass back. 5x Telephoto camera with the longest optical zoom of any iPhone ever. A17 Pro chip.",
        "specifications": {
            "Brand": "Apple",
            "Model Name": "iPhone 15 Pro Max",
            "Operating System": "iOS 17",
            "Cellular Technology": "5G",
            "Screen Size": "6.7 Inches Super Retina XDR",
            "Storage": "256GB",
            "Processor": "A17 Pro chip with 6-core GPU"
        },
        "variants": [
            {
                "sku": "IPHONE15PROMAX-NAT-256",
                "attributes": {"color": "Natural Titanium", "storage": "256 GB"},
                "mrp": 159900.0,
                "selling_price": 154900.0,
                "quantity": 30
            }
        ],
        "images": [
            "https://images.unsplash.com/photo-1592750475338-74b7b21085ab?auto=format&fit=crop&w=1000&q=80",
            "https://images.unsplash.com/photo-1510557880182-3d4d3cba35a5?auto=format&fit=crop&w=1000&q=80"
        ]
    },
    {
        "title": "Apple iPhone 15 Pro (128 GB) - Natural Titanium",
        "slug": "apple-iphone-15-pro-128gb-natural-titanium",
        "category_slug": "mobiles",
        "brand_name": "Apple",
        "vendor_name": "Apple Authorized Reseller India",
        "vendor_slug": "apple-india",
        "description": "iPhone 15 Pro features a strong and light aerospace-grade titanium design with textured matte-glass back. Dynamic Island bubbles up alerts and Live Activities. 48MP Main camera.",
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
            "https://images.unsplash.com/photo-1510557880182-3d4d3cba35a5?auto=format&fit=crop&w=1000&q=80"
        ]
    },
    {
        "title": "Samsung Galaxy S24 Ultra 5G (Titanium Gray, 12GB RAM, 256GB Storage)",
        "slug": "samsung-galaxy-s24-ultra-5g-titanium-gray",
        "category_slug": "mobiles",
        "brand_name": "Samsung",
        "vendor_name": "Samsung Plaza Direct",
        "vendor_slug": "samsung-plaza",
        "description": "Meet Galaxy S24 Ultra, the ultimate form of Galaxy Ultra with a new titanium exterior and a 17.25cm flat display. 200MP camera meets AI-powered Photo Assist.",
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
            "https://images.unsplash.com/photo-1610945415295-d9bbf067e59c?auto=format&fit=crop&w=1000&q=80"
        ]
    },
    {
        "title": "OnePlus 12 5G (Flowy Emerald, 16GB RAM, 512GB Storage)",
        "slug": "oneplus-12-5g-flowy-emerald",
        "category_slug": "mobiles",
        "brand_name": "OnePlus",
        "vendor_name": "Samsung Plaza Direct",
        "vendor_slug": "samsung-plaza",
        "description": "Powered by Snapdragon 8 Gen 3 Mobile Platform with 4th Gen Hasselblad Camera for Mobile and 5400 mAh Battery with 100W SUPERVOOC charging.",
        "specifications": {
            "Brand": "OnePlus",
            "RAM": "16 GB",
            "Storage": "512 GB",
            "Display": "6.82 inch 120Hz ProXDR"
        },
        "variants": [
            {
                "sku": "OP12-EMR-512",
                "attributes": {"color": "Flowy Emerald", "storage": "512 GB"},
                "mrp": 69999.0,
                "selling_price": 64999.0,
                "quantity": 20
            }
        ],
        "images": [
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
        "description": "Two processors and eight microphones for unprecedented noise cancellation. Superb sound quality with specially designed 30mm driver unit. Up to 30-hour battery life.",
        "specifications": {
            "Brand": "Sony",
            "Noise Cancellation": "Dual Processor Auto NC Optimizer",
            "Battery Life": "30 Hours Playback"
        },
        "variants": [
            {
                "sku": "SONY-XM5-BLK",
                "attributes": {"color": "Midnight Black"},
                "mrp": 34990.0,
                "selling_price": 26990.0,
                "quantity": 40
            }
        ],
        "images": [
            "https://images.unsplash.com/photo-1505740420928-5e560c06d30e?auto=format&fit=crop&w=1000&q=80"
        ]
    },
    {
        "title": "Apple MacBook Air M3 15-inch (16GB Unified Memory, 512GB SSD)",
        "slug": "apple-macbook-air-m3-15-inch",
        "category_slug": "electronics",
        "brand_name": "Apple",
        "vendor_name": "Apple Authorized Reseller India",
        "vendor_slug": "apple-india",
        "description": "Supercharged by the M3 chip. Strikingly thin design with up to 18 hours of battery life and a stunning 15.3-inch Liquid Retina display.",
        "specifications": {
            "Brand": "Apple",
            "Chip": "Apple M3",
            "Memory": "16GB Unified RAM",
            "Storage": "512GB SSD"
        },
        "variants": [
            {
                "sku": "MBAIR15-M3-512",
                "attributes": {"color": "Space Gray", "storage": "512 GB"},
                "mrp": 154900.0,
                "selling_price": 144900.0,
                "quantity": 15
            }
        ],
        "images": [
            "https://images.unsplash.com/photo-1517336714731-489689fd1ca8?auto=format&fit=crop&w=1000&q=80"
        ]
    },
    {
        "title": "Cosmic Byte CB-GK-16 Mechanical RGB Gaming Keyboard",
        "slug": "cosmic-byte-mechanical-keyboard",
        "category_slug": "electronics",
        "brand_name": "Cosmic Byte",
        "vendor_name": "Sony World India",
        "vendor_slug": "sony-world",
        "description": "Compact mechanical gaming keyboard with Outemu Blue switches, customizable RGB backlighting, and braided cable for esports grade performance.",
        "specifications": {
            "Brand": "Cosmic Byte",
            "Switch Type": "Mechanical Blue",
            "Backlight": "Full RGB Per-Key"
        },
        "variants": [
            {
                "sku": "CB-GK16-RGB",
                "attributes": {"color": "Black RGB"},
                "mrp": 3299.0,
                "selling_price": 1899.0,
                "quantity": 50
            }
        ],
        "images": [
            "https://images.unsplash.com/photo-1587829741301-dc798b83add3?auto=format&fit=crop&w=1000&q=80"
        ]
    },
    {
        "title": "Nike Air Max 270 React Sports Running Shoes",
        "slug": "nike-air-max-270-react",
        "category_slug": "fashion",
        "brand_name": "Nike",
        "vendor_name": "Titan Company Official",
        "vendor_slug": "titan-official",
        "description": "Nike Air Max 270 React delivers unmatched, all-day comfort with a full-length Nike React foam midsole and large Max Air 270 unit.",
        "specifications": {
            "Brand": "Nike",
            "Sole Material": "Rubber React Cushion",
            "Closure": "Lace-Up",
            "Occasion": "Running & Lifestyle"
        },
        "variants": [
            {
                "sku": "NIKE-AM270-BLK-9",
                "attributes": {"color": "Black/White", "size": "UK 9"},
                "mrp": 12995.0,
                "selling_price": 6495.0,
                "quantity": 35
            }
        ],
        "images": [
            "https://images.unsplash.com/photo-1542291026-7eec264c27ff?auto=format&fit=crop&w=1000&q=80"
        ]
    },
    {
        "title": "Levi's Men's 511 Slim Fit Mid Rise Stretchable Jeans",
        "slug": "levis-mens-511-slim-fit-jeans",
        "category_slug": "fashion",
        "brand_name": "Levi's",
        "vendor_name": "Titan Company Official",
        "vendor_slug": "titan-official",
        "description": "A modern slim with room to move. Added stretch for all-day comfort and mobility. The definitive contemporary slim jean.",
        "specifications": {
            "Brand": "Levi's",
            "Fit": "Slim Fit",
            "Fabric": "99% Cotton, 1% Elastane"
        },
        "variants": [
            {
                "sku": "LEVI-511-BLU-32",
                "attributes": {"color": "Dark Indigo", "waist": "32"},
                "mrp": 3999.0,
                "selling_price": 2199.0,
                "quantity": 40
            }
        ],
        "images": [
            "https://images.unsplash.com/photo-1541099649105-f69ad21f3246?auto=format&fit=crop&w=1000&q=80"
        ]
    },
    {
        "title": "Philips Digital Touch Air Fryer HD9252/90 (4.1 Litre, Rapid Air Technology)",
        "slug": "philips-digital-touch-air-fryer-4l",
        "category_slug": "home-kitchen",
        "brand_name": "Philips",
        "vendor_name": "Home Appliances Hub",
        "vendor_slug": "home-appliances-hub",
        "description": "Healthy cooking with Rapid Air Technology. Fry with up to 90% less fat. Touch screen with 7 presets including frozen snacks, fresh fries, and grilling.",
        "specifications": {
            "Capacity": "4.1 Litres",
            "Power": "1400 Watts",
            "Technology": "Rapid Air"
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
        "title": "Solimo 100% Cotton King Size Glace Floral Bedsheet with 2 Pillow Covers",
        "slug": "solimo-cotton-king-size-bedsheet",
        "category_slug": "home-kitchen",
        "brand_name": "Solimo",
        "vendor_name": "Home Appliances Hub",
        "vendor_slug": "home-appliances-hub",
        "description": "Premium 100% pure combed cotton king size bedsheet with soft breathable weave and vibrant fade-resistant floral print.",
        "specifications": {
            "Brand": "Solimo",
            "Material": "100% Combed Cotton",
            "Thread Count": "200 TC"
        },
        "variants": [
            {
                "sku": "SOLIMO-BED-KING-FLR",
                "attributes": {"color": "Ocean Blue Floral", "size": "King Size"},
                "mrp": 1499.0,
                "selling_price": 899.0,
                "quantity": 60
            }
        ],
        "images": [
            "https://images.unsplash.com/photo-1522771739844-6a9f6d5f14af?auto=format&fit=crop&w=1000&q=80"
        ]
    },
    {
        "title": "Samsung 55-inch Crystal 4K Vivid Pro Ultra HD Smart LED TV",
        "slug": "samsung-55-inch-crystal-4k",
        "category_slug": "appliances",
        "brand_name": "Samsung",
        "vendor_name": "Samsung Plaza Direct",
        "vendor_slug": "samsung-plaza",
        "description": "Crystal Processor 4K delivers true-to-life color shades with PurColor and HDR. Smart Hub for Netflix, Prime Video, Disney+ Hotstar, and YouTube.",
        "specifications": {
            "Brand": "Samsung",
            "Screen Size": "55 Inches",
            "Resolution": "4K Ultra HD (3840 x 2160)",
            "Refresh Rate": "60 Hertz"
        },
        "variants": [
            {
                "sku": "SAMS-TV55-4K",
                "attributes": {"screen": "55 Inch"},
                "mrp": 64900.0,
                "selling_price": 37990.0,
                "quantity": 25
            }
        ],
        "images": [
            "https://images.unsplash.com/photo-1593359677879-a4bb92f829d1?auto=format&fit=crop&w=1000&q=80"
        ]
    },
    {
        "title": "LG 7 Kg 5 Star Inverter Fully-Automatic Front Loading Washing Machine",
        "slug": "lg-7kg-inverter-front-load-washing-machine",
        "category_slug": "appliances",
        "brand_name": "LG",
        "vendor_name": "Home Appliances Hub",
        "vendor_slug": "home-appliances-hub",
        "description": "6 Motion Direct Drive technology moves the wash drum in multiple directions for ultra clean clothes with Steam wash and 5 Star Energy Rating.",
        "specifications": {
            "Brand": "LG",
            "Capacity": "7 Kilograms",
            "Energy Rating": "5 Star",
            "RPM": "1200 RPM"
        },
        "variants": [
            {
                "sku": "LG-WM7-FRONT",
                "attributes": {"color": "Middle Black"},
                "mrp": 38990.0,
                "selling_price": 28990.0,
                "quantity": 18
            }
        ],
        "images": [
            "https://images.unsplash.com/photo-1626806787461-102c1bfaaea1?auto=format&fit=crop&w=1000&q=80"
        ]
    },
    {
        "title": "Philips All-in-One Trimmer Series 7000 (14-in-1 Grooming Kit)",
        "slug": "philips-all-in-one-trimmer-7000",
        "category_slug": "beauty",
        "brand_name": "Philips",
        "vendor_name": "Home Appliances Hub",
        "vendor_slug": "home-appliances-hub",
        "description": "14 premium tools for face, hair and body grooming with DualCut technology and self-sharpening blades with up to 120 minutes of cordless run time.",
        "specifications": {
            "Brand": "Philips",
            "Battery Life": "120 Minutes",
            "Attachments": "14 Premium Tools"
        },
        "variants": [
            {
                "sku": "PHILIPS-TRIM-7000",
                "attributes": {"color": "Metallic Silver"},
                "mrp": 4995.0,
                "selling_price": 3499.0,
                "quantity": 45
            }
        ],
        "images": [
            "https://images.unsplash.com/photo-1621607512214-68297480165e?auto=format&fit=crop&w=1000&q=80"
        ]
    },
    {
        "title": "Minimalist 10% Niacinamide Face Serum with Zinc for Blemish & Oil Control",
        "slug": "minimalist-10-percent-niacinamide-serum",
        "category_slug": "beauty",
        "brand_name": "Minimalist",
        "vendor_name": "Home Appliances Hub",
        "vendor_slug": "home-appliances-hub",
        "description": "Nourishing daily serum packed with pure 10% Vitamin B3 (Niacinamide) and Zinc PCA to visibly reduce dark spots, soothe acne blemishes, and balance sebum.",
        "specifications": {
            "Brand": "Minimalist",
            "Skin Type": "All Skin Types",
            "Volume": "30 ml"
        },
        "variants": [
            {
                "sku": "MIN-NIAC-30ML",
                "attributes": {"volume": "30 ml"},
                "mrp": 599.0,
                "selling_price": 569.0,
                "quantity": 80
            }
        ],
        "images": [
            "https://images.unsplash.com/photo-1620916566398-39f1143ab7be?auto=format&fit=crop&w=1000&q=80"
        ]
    },
    {
        "title": "Tata Tea Gold Premium Black Tea with Gently Rolled Long Leaves (1 kg)",
        "slug": "tata-tea-gold-premium-1kg",
        "category_slug": "grocery",
        "brand_name": "Tata",
        "vendor_name": "Home Appliances Hub",
        "vendor_slug": "home-appliances-hub",
        "description": "Exquisite blend of fine Assam tea and long rolled aromatic tea leaves for an irresistible aroma and rich golden cup of tea.",
        "specifications": {
            "Brand": "Tata",
            "Weight": "1 Kilogram",
            "Form": "Loose Leaves"
        },
        "variants": [
            {
                "sku": "TATA-GOLD-1KG",
                "attributes": {"weight": "1 kg"},
                "mrp": 620.0,
                "selling_price": 485.0,
                "quantity": 100
            }
        ],
        "images": [
            "https://images.unsplash.com/photo-1576092768241-dec231879fc3?auto=format&fit=crop&w=1000&q=80"
        ]
    },
    {
        "title": "Happilo Premium California Roasted & Salted Almonds (500 g)",
        "slug": "happilo-california-roasted-almonds-500g",
        "category_slug": "grocery",
        "brand_name": "Happilo",
        "vendor_name": "Home Appliances Hub",
        "vendor_slug": "home-appliances-hub",
        "description": "Crunchy, perfectly roasted, lightly Himalayan pink salted California almonds. Rich in Vitamin E, plant protein, and healthy dietary fiber.",
        "specifications": {
            "Brand": "Happilo",
            "Weight": "500 Grams",
            "Type": "Dry Fruits"
        },
        "variants": [
            {
                "sku": "HAPP-ALMOND-500G",
                "attributes": {"weight": "500 g"},
                "mrp": 695.0,
                "selling_price": 429.0,
                "quantity": 90
            }
        ],
        "images": [
            "https://images.unsplash.com/photo-1508736793122-f516e3ba5569?auto=format&fit=crop&w=1000&q=80"
        ]
    },
    {
        "title": "Atomic Habits: An Easy & Proven Way to Build Good Habits by James Clear",
        "slug": "atomic-habits-james-clear-hardcover",
        "category_slug": "books",
        "brand_name": "Penguin",
        "vendor_name": "Apple Authorized Reseller India",
        "vendor_slug": "apple-india",
        "description": "The landmark #1 New York Times bestseller with over 15 million copies sold. Learn how small changes can produce remarkable, life-changing results.",
        "specifications": {
            "Author": "James Clear",
            "Format": "Hardcover",
            "Language": "English",
            "Pages": "320"
        },
        "variants": [
            {
                "sku": "BOOK-ATOMIC-HABITS",
                "attributes": {"format": "Hardcover"},
                "mrp": 799.0,
                "selling_price": 499.0,
                "quantity": 120
            }
        ],
        "images": [
            "https://images.unsplash.com/photo-1544716278-ca5e3f4abd8c?auto=format&fit=crop&w=1000&q=80"
        ]
    },
    {
        "title": "LEGO Creator 3in1 Mighty Dinosaurs Building Toy Kit (174 Pieces)",
        "slug": "lego-creator-3in1-mighty-dinosaurs",
        "category_slug": "toys-baby",
        "brand_name": "LEGO",
        "vendor_name": "Apple Authorized Reseller India",
        "vendor_slug": "apple-india",
        "description": "Rebuild this 3in1 dinosaur toy into a ferocious T. rex, a Triceratops or a Pterodactyl. Features posable joints, bright orange eyes and sharp teeth.",
        "specifications": {
            "Brand": "LEGO",
            "Pieces": "174",
            "Age Range": "7-12 Years"
        },
        "variants": [
            {
                "sku": "LEGO-DINO-31058",
                "attributes": {"pieces": "174"},
                "mrp": 1599.0,
                "selling_price": 1299.0,
                "quantity": 40
            }
        ],
        "images": [
            "https://images.unsplash.com/photo-1585366119957-e9730b6d0f60?auto=format&fit=crop&w=1000&q=80"
        ]
    },
    {
        "title": "Boldfit TPE Yoga Mat for Men and Women with Anti-Slip Texture (6mm)",
        "slug": "boldfit-tpe-yoga-mat-anti-slip",
        "category_slug": "sports-fitness",
        "brand_name": "Boldfit",
        "vendor_name": "Titan Company Official",
        "vendor_slug": "titan-official",
        "description": "Eco-friendly dual-layered TPE material provides superior cushioning and non-slip grip for intense yoga, Pilates, and floor workout routines.",
        "specifications": {
            "Brand": "Boldfit",
            "Thickness": "6 mm",
            "Material": "Eco-friendly TPE"
        },
        "variants": [
            {
                "sku": "BOLDFIT-YOGA-TEAL",
                "attributes": {"color": "Teal Blue"},
                "mrp": 1999.0,
                "selling_price": 899.0,
                "quantity": 55
            }
        ],
        "images": [
            "https://images.unsplash.com/photo-1592432678016-e910b452f9a2?auto=format&fit=crop&w=1000&q=80"
        ]
    },
    {
        "title": "Green Soul Jupiter Superb Ergonomic Office Chair with 2D Lumbar Support",
        "slug": "green-soul-jupiter-ergonomic-office-chair",
        "category_slug": "furniture",
        "brand_name": "Green Soul",
        "vendor_name": "Home Appliances Hub",
        "vendor_slug": "home-appliances-hub",
        "description": "Ergonomic high-back breathable mesh chair with adjustable 2D headrest, multi-lock synchro tilting mechanism, and Class 4 gas lift for work-from-home.",
        "specifications": {
            "Brand": "Green Soul",
            "Material": "Breathable Mesh",
            "Weight Capacity": "120 kg"
        },
        "variants": [
            {
                "sku": "GREENS-JUPITER-BLK",
                "attributes": {"color": "Smart Black"},
                "mrp": 17990.0,
                "selling_price": 8490.0,
                "quantity": 20
            }
        ],
        "images": [
            "https://images.unsplash.com/photo-1586023492125-27b2c045efd7?auto=format&fit=crop&w=1000&q=80"
        ]
    },
    {
        "title": "Bosch Aquatak 125 High Pressure Universal Car Washer (1500W)",
        "slug": "bosch-aquatak-125-car-washer",
        "category_slug": "automotive",
        "brand_name": "Bosch",
        "vendor_name": "Home Appliances Hub",
        "vendor_slug": "home-appliances-hub",
        "description": "125-bar pressure washer with innovative 3-in-1 nozzle for versatile cleaning of cars, bikes, driveways, and outdoor furniture.",
        "specifications": {
            "Brand": "Bosch",
            "Power": "1500 Watts",
            "Max Pressure": "125 Bar"
        },
        "variants": [
            {
                "sku": "BOSCH-AQUATAK-125",
                "attributes": {"power": "1500 W"},
                "mrp": 14500.0,
                "selling_price": 8999.0,
                "quantity": 15
            }
        ],
        "images": [
            "https://images.unsplash.com/photo-1520340356584-f9917d1eea6f?auto=format&fit=crop&w=1000&q=80"
        ]
    },
    {
        "title": "Revital H Daily Health Supplement Capsules with Ginseng & Multivitamins (60s)",
        "slug": "revital-h-daily-health-supplement-60-capsules",
        "category_slug": "pharmacy",
        "brand_name": "Revital",
        "vendor_name": "Home Appliances Hub",
        "vendor_slug": "home-appliances-hub",
        "description": "Combination of 10 vitamins, 9 minerals, and natural Ginseng extract to keep you energized, maintain immunity, and improve stamina all day long.",
        "specifications": {
            "Brand": "Revital",
            "Quantity": "60 Capsules",
            "Key Ingredients": "Natural Ginseng, Multivitamins"
        },
        "variants": [
            {
                "sku": "REVITAL-H-60",
                "attributes": {"pack": "60 Capsules"},
                "mrp": 550.0,
                "selling_price": 475.0,
                "quantity": 110
            }
        ],
        "images": [
            "https://images.unsplash.com/photo-1584308666744-24d5c474f2ae?auto=format&fit=crop&w=1000&q=80"
        ]
    },
    {
        "title": "Titan Neo Analog Dial Quartz Mens Stainless Steel Watch",
        "slug": "titan-neo-analog-dial-quartz-mens-watch",
        "category_slug": "jewellery-watches",
        "brand_name": "Titan",
        "vendor_name": "Titan Company Official",
        "vendor_slug": "titan-official",
        "description": "Classic contemporary styling from Titan. Water resistant up to 50 meters with precision mineral glass and durable stainless steel links.",
        "specifications": {
            "Brand": "Titan",
            "Movement": "Quartz",
            "Band Material": "Stainless Steel"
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
                    contact_email=f"{v_slug}@ecommerce.in",
                    contact_phone="+919876543210",
                    business_type="PRIVATE_LIMITED",
                    pan_number="AAACB1234D",
                    status=VendorStatusEnum.APPROVED
                )
                session.add(v)
                await session.flush()
            vendor_map[v_slug] = v.id

    # Ensure Products
    inserted_count = 0
    for p in PRODUCTS_SEED_DATA:
        res = await session.execute(select(Product).where(Product.slug == p["slug"]))
        existing = res.scalar_one_or_none()
        if existing:
            # Update images for existing products so live catalog always has latest URLs
            from sqlalchemy import delete
            await session.execute(delete(ProductImage).where(ProductImage.product_id == existing.id))
            for idx, img_url in enumerate(p["images"]):
                img = ProductImage(
                    id=uuid.uuid4(),
                    product_id=existing.id,
                    image_url=img_url,
                    is_primary=(idx == 0),
                    display_order=idx
                )
                session.add(img)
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

        inserted_count += 1

    await session.commit()
    print(f"Catalog seeded successfully! {inserted_count} new products inserted.")

async def main():
    async with AsyncSessionLocal() as session:
        await seed_data(session)

if __name__ == "__main__":
    asyncio.run(main())
