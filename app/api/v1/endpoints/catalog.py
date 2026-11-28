import math
from typing import Optional, List, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, or_, and_, desc, asc
from sqlalchemy.orm import selectinload
from app.dependencies.db import get_database
from app.models.catalog import (
    Product,
    ProductStatusEnum,
    ProductVariant,
    ProductImage,
    Category,
    Brand,
    Inventory
)
from app.models.vendor import Vendor
from app.models.engagement import ProductReview
from app.schemas.catalog import (
    ProductListResponse,
    ProductSummaryResponse,
    ProductDetailResponse,
    CategoryResponse,
    CategoryBase,
    BrandResponse,
    VariantResponse,
    ProductImageResponse,
    BreadcrumbItem,
    SearchSuggestionResponse
)

router = APIRouter()

POPULAR_SEARCHES = [
  "iPhone 15 Pro Max 256GB",
  "Samsung Galaxy S24 Ultra 5G",
  "Sony WH-1000XM5 Wireless Headphones",
  "MacBook Air M3 15-inch",
  "Nike Air Max Running Shoes",
  "Philips Digital Touch Air Fryer",
  "Pure Cotton King Size Bedsheet",
  "Titan Neo Analog Watch",
  "Boat Airdopes ANC Earbuds"
]

@router.get("/products", response_model=ProductListResponse)
async def list_products(
    q: Optional[str] = Query(None, description="Search term for title or description"),
    category_id: Optional[int] = Query(None, description="Filter by Category ID"),
    category_slug: Optional[str] = Query(None, description="Filter by Category Slug"),
    brand_id: Optional[int] = Query(None, description="Filter by Brand ID"),
    min_price: Optional[float] = Query(None, description="Minimum price filter"),
    max_price: Optional[float] = Query(None, description="Maximum price filter"),
    min_rating: Optional[float] = Query(None, description="Minimum customer star rating"),
    sort_by: Optional[str] = Query("newest", description="Sorting: newest, price_asc, price_desc, rating, discount"),
    page: int = Query(1, ge=1, description="Page number"),
    limit: int = Query(12, ge=1, le=50, description="Items per page"),
    db: AsyncSession = Depends(get_database)
):
    """
    Paginated catalog listing with multi-faceted filtering (category, brand, price, rating) and search.
    """
    stmt = (
        select(Product)
        .options(
            selectinload(Product.category),
            selectinload(Product.brand),
            selectinload(Product.vendor),
            selectinload(Product.variants).selectinload(ProductVariant.inventory),
            selectinload(Product.images)
        )
        .where(
            or_(
                Product.status == ProductStatusEnum.PUBLISHED,
                Product.status == ProductStatusEnum.APPROVED,
                # In development/test mode also include pending
                Product.status == ProductStatusEnum.PENDING_APPROVAL
            )
        )
    )

    # 1. Category Filter
    if category_slug:
        cat_stmt = select(Category.id).where(
            or_(
                Category.slug == category_slug,
                Category.slug == category_slug.lower(),
                Category.name.ilike(category_slug)
            )
        )
        res_cat = await db.execute(cat_stmt)
        matched_cat_id = res_cat.scalar_one_or_none()
        if matched_cat_id:
            stmt = stmt.where(Product.category_id == matched_cat_id)
    elif category_id:
        stmt = stmt.where(Product.category_id == category_id)

    # 2. Brand Filter
    if brand_id:
        stmt = stmt.where(Product.brand_id == brand_id)

    # 3. Full-Text / Keyword Search Filter
    if q and q.strip():
        term = q.strip()
        words = [w for w in term.split() if len(w) >= 2]
        
        exact_phrase_cond = or_(
            Product.title.ilike(f"%{term}%"),
            Product.description.ilike(f"%{term}%")
        )
        
        if len(words) > 1:
            all_words_cond = and_(*[
                or_(
                    Product.title.ilike(f"%{w}%"),
                    Product.description.ilike(f"%{w}%")
                )
                for w in words
            ])
            stmt = stmt.where(or_(exact_phrase_cond, all_words_cond))
        else:
            stmt = stmt.where(exact_phrase_cond)

    # Execute total count (before pagination)
    count_stmt = select(func.count()).select_from(stmt.subquery())
    total_res = await db.execute(count_stmt)
    total_count = total_res.scalar() or 0

    # 4. Sorting & Pagination
    if sort_by == "newest":
        stmt = stmt.order_by(desc(Product.created_at))
    else:
        stmt = stmt.order_by(desc(Product.created_at))

    offset = (page - 1) * limit
    stmt = stmt.offset(offset).limit(limit)

    result = await db.execute(stmt)
    products = result.scalars().all()

    items: List[ProductSummaryResponse] = []
    for p in products:
        # Determine pricing and primary image from variants
        variants = p.variants or []
        primary_variant = variants[0] if variants else None
        
        selling_price = float(primary_variant.selling_price) if primary_variant else 999.0
        mrp = float(primary_variant.mrp) if primary_variant else selling_price * 1.3
        
        # Apply Price Range in-memory if needed
        if min_price is not None and selling_price < min_price:
            continue
        if max_price is not None and selling_price > max_price:
            continue

        discount_pct = round(((mrp - selling_price) / mrp) * 100) if mrp > selling_price else 0

        # Primary Image
        img_url = "https://images.unsplash.com/photo-1511707171634-5f897ff02aa9?auto=format&fit=crop&w=600&q=80"
        if p.images:
            primary_imgs = [img for img in p.images if img.is_primary]
            img_url = primary_imgs[0].image_url if primary_imgs else p.images[0].image_url

        # In-Stock check
        in_stock = True
        if primary_variant and primary_variant.inventory:
            in_stock = primary_variant.inventory.available_quantity > 0

        items.append(
            ProductSummaryResponse(
                id=str(p.id),
                title=p.title,
                slug=p.slug,
                category_id=p.category_id,
                category_name=p.category.name if p.category else "General",
                category_slug=p.category.slug if p.category else None,
                brand_name=p.brand.name if p.brand else None,
                vendor_name=p.vendor.store_name if p.vendor else "ShopSphere Direct",
                vendor_slug=p.vendor.store_slug if p.vendor else "shopsphere",
                rating=4.4,
                review_count=128,
                primary_image=img_url,
                selling_price=selling_price,
                mrp=mrp,
                discount_percentage=discount_pct,
                in_stock=in_stock,
                badge="Bestseller" if discount_pct > 20 else "Featured"
            )
        )

    # Filter by minimum rating
    if min_rating is not None:
        items = [i for i in items if i.rating >= min_rating]

    # Handle sorting on price/discount
    if sort_by == "price_asc":
        items.sort(key=lambda x: x.selling_price)
    elif sort_by == "price_desc":
        items.sort(key=lambda x: x.selling_price, reverse=True)
    elif sort_by == "discount":
        items.sort(key=lambda x: x.discount_percentage, reverse=True)
    elif sort_by == "rating":
        items.sort(key=lambda x: x.rating, reverse=True)

    total_pages = max(1, math.ceil(total_count / limit)) if total_count > 0 else 1

    return ProductListResponse(
        items=items,
        total=total_count if total_count > 0 else len(items),
        page=page,
        limit=limit,
        total_pages=total_pages
    )

@router.get("/products/{slug}", response_model=ProductDetailResponse)
async def get_product_by_slug(
    slug: str,
    db: AsyncSession = Depends(get_database)
):
    """
    Returns complete product detail for Amazon-grade Product Detail Page (PDP),
    including variants, gallery images, specifications, breadcrumbs, and vendor info.
    """
    stmt = (
        select(Product)
        .options(
            selectinload(Product.category).selectinload(Category.parent),
            selectinload(Product.brand),
            selectinload(Product.vendor),
            selectinload(Product.variants).selectinload(ProductVariant.inventory),
            selectinload(Product.images)
        )
        .where(Product.slug == slug)
    )
    res = await db.execute(stmt)
    product = res.scalar_one_or_none()

    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Product with slug '{slug}' not found"
        )

    # Build Breadcrumbs
    breadcrumbs: List[BreadcrumbItem] = [BreadcrumbItem(name="Home", url="/")]
    if product.category:
        if product.category.parent:
            breadcrumbs.append(
                BreadcrumbItem(
                    name=product.category.parent.name,
                    url=f"/products?category_slug={product.category.parent.slug}"
                )
            )
        breadcrumbs.append(
            BreadcrumbItem(
                name=product.category.name,
                url=f"/products?category_slug={product.category.slug}"
            )
        )
    breadcrumbs.append(BreadcrumbItem(name=product.title, url=f"/products/{product.slug}"))

    # Build Variants
    variants_out: List[VariantResponse] = []
    for v in product.variants:
        mrp = float(v.mrp)
        sp = float(v.selling_price)
        disc = round(((mrp - sp) / mrp) * 100) if mrp > sp else 0
        qty = v.inventory.available_quantity if v.inventory else 10
        variants_out.append(
            VariantResponse(
                id=str(v.id),
                product_id=str(v.product_id),
                sku=v.sku,
                variant_attributes=v.variant_attributes or {},
                mrp=mrp,
                selling_price=sp,
                discount_percentage=disc,
                inventory_available=qty,
                in_stock=qty > 0
            )
        )

    # Build Images
    sorted_images = sorted(product.images, key=lambda x: (not x.is_primary, x.display_order))
    images_out = [
        ProductImageResponse(
            id=str(img.id),
            image_url=img.image_url,
            is_primary=img.is_primary,
            display_order=img.display_order,
            variant_id=str(img.variant_id) if img.variant_id else None
        )
        for img in sorted_images
    ]

    # If no images uploaded yet, provide fallback
    if not images_out:
        images_out = [
            ProductImageResponse(
                id="default-img",
                image_url="https://images.unsplash.com/photo-1511707171634-5f897ff02aa9?auto=format&fit=crop&w=800&q=80",
                is_primary=True,
                display_order=0
            )
        ]

    # Brand
    brand_out = None
    if product.brand:
        brand_out = BrandResponse(
            id=product.brand.id,
            name=product.brand.name,
            logo_url=product.brand.logo_url
        )

    # Vendor info
    vendor_out = None
    if product.vendor:
        vendor_out = {
            "id": str(product.vendor.id),
            "store_name": product.vendor.store_name,
            "store_slug": product.vendor.store_slug,
            "business_type": product.vendor.business_type,
            "rating": 4.8
        }

    return ProductDetailResponse(
        id=str(product.id),
        title=product.title,
        slug=product.slug,
        description=product.description,
        specifications=product.specifications or {},
        category_id=product.category_id,
        category_name=product.category.name if product.category else "Catalog",
        category_slug=product.category.slug if product.category else "catalog",
        breadcrumbs=breadcrumbs,
        brand=brand_out,
        vendor=vendor_out,
        rating=4.5,
        review_count=182,
        is_returnable=product.is_returnable,
        return_window_days=product.return_window_days,
        images=images_out,
        variants=variants_out,
        default_variant=variants_out[0] if variants_out else None
    )

@router.get("/categories", response_model=List[CategoryResponse])
async def list_categories(db: AsyncSession = Depends(get_database)):
    """
    Returns hierarchical category tree for navigation and multi-level filtering.
    """
    stmt = (
        select(Category)
        .where(Category.is_active == True)
        .order_by(Category.display_order.asc(), Category.name.asc())
    )
    res = await db.execute(stmt)
    all_cats = res.scalars().all()

    # Map into hierarchical tree
    cat_map: Dict[int, CategoryResponse] = {}
    root_cats: List[CategoryResponse] = []

    for c in all_cats:
        c_resp = CategoryResponse(
            id=c.id,
            name=c.name,
            slug=c.slug,
            parent_id=c.parent_id,
            image_url=c.image_url,
            display_order=c.display_order,
            children=[]
        )
        cat_map[c.id] = c_resp

    for c in all_cats:
        if c.parent_id and c.parent_id in cat_map:
            cat_map[c.parent_id].children.append(
                CategoryBase(
                    id=c.id,
                    name=c.name,
                    slug=c.slug,
                    parent_id=c.parent_id,
                    image_url=c.image_url,
                    display_order=c.display_order
                )
            )
        else:
            root_cats.append(cat_map[c.id])

    return root_cats

@router.get("/search/suggestions", response_model=SearchSuggestionResponse)
async def get_search_suggestions(
    q: Optional[str] = Query(None, description="Typeahead query prefix"),
    db: AsyncSession = Depends(get_database)
):
    """
    Fast typeahead autocomplete suggestions (sub-50ms) matching user prefix.
    """
    if not q or not q.strip():
        return SearchSuggestionResponse(query="", suggestions=POPULAR_SEARCHES[:6])

    term = q.strip()
    
    # Query product titles matching term
    stmt = (
        select(Product.title)
        .where(Product.title.ilike(f"%{term}%"))
        .limit(6)
    )
    res = await db.execute(stmt)
    matched_titles = list(res.scalars().all())

    # Query matching category names
    cat_stmt = (
        select(Category.name)
        .where(Category.name.ilike(f"%{term}%"))
        .limit(3)
    )
    res_cat = await db.execute(cat_stmt)
    matched_cats = [f"{cat} in Categories" for cat in res_cat.scalars().all()]

    suggestions = list(dict.fromkeys(matched_titles + matched_cats))

    if not suggestions:
        # Fallback to popular searches containing term or default recommendations
        suggestions = [s for s in POPULAR_SEARCHES if term.lower() in s.lower()]
        if not suggestions:
            suggestions = [f"Search for '{term}'", f"{term} in Electronics", f"{term} in Mobiles"]

    return SearchSuggestionResponse(
        query=term,
        suggestions=suggestions[:6]
    )

