import sys
import os
import asyncio
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.pool import StaticPool

# Ensure backend root is in sys.path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.main import app as fastapi_app
from app.core.database import Base, get_db
from app.dependencies.db import get_database
from app.models.user import Role
from app.models.catalog import Category
import app.models  # register all 32 models
from scripts.seed_catalog import seed_data

CATEGORIES_INIT = [
    (1, "Mobiles", "mobiles"),
    (2, "Electronics", "electronics"),
    (3, "Fashion", "fashion"),
    (4, "Home & Kitchen", "home-kitchen"),
    (5, "Appliances", "appliances"),
    (6, "Beauty & Grooming", "beauty"),
    (7, "Grocery", "grocery"),
    (8, "Books", "books"),
    (9, "Toys & Baby", "toys-baby"),
    (10, "Sports & Fitness", "sports-fitness"),
    (11, "Furniture", "furniture"),
    (12, "Automotive", "automotive"),
    (13, "Pharmacy", "pharmacy"),
    (14, "Jewellery & Watches", "jewellery-watches"),
]

@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()

@pytest.fixture(scope="session", autouse=True)
def setup_test_db(event_loop):
    test_engine = create_async_engine(
        "sqlite+aiosqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    async def _init_models():
        async with test_engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        
        TestSession = async_sessionmaker(bind=test_engine, class_=AsyncSession, expire_on_commit=False)
        async with TestSession() as session:
            # 1. Seed roles
            session.add(Role(id=1, name="customer"))
            session.add(Role(id=2, name="vendor"))
            session.add(Role(id=3, name="admin"))

            # 2. Seed categories
            for cat_id, cat_name, cat_slug in CATEGORIES_INIT:
                session.add(Category(id=cat_id, name=cat_name, slug=cat_slug, is_active=True))

            await session.commit()

            # 3. Seed rich catalog data
            await seed_data(session)
            
    event_loop.run_until_complete(_init_models())

    TestSession = async_sessionmaker(bind=test_engine, class_=AsyncSession, expire_on_commit=False)

    async def override_get_db():
        async with TestSession() as session:
            yield session

    fastapi_app.dependency_overrides[get_db] = override_get_db
    fastapi_app.dependency_overrides[get_database] = override_get_db

    yield

    fastapi_app.dependency_overrides.clear()

@pytest.fixture(scope="session")
def client():
    with TestClient(fastapi_app) as test_client:
        yield test_client
