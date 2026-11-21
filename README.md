# ShopSphere Backend API

Enterprise Multi-Vendor E-Commerce Backend powered by **FastAPI**, **PostgreSQL (Supabase)**, **SQLAlchemy 2.0 Async**, **Alembic**, and **Razorpay Sandbox**.

---

## 🚀 Key Features

- **Multi-Vendor Architecture**: Isolated vendor catalogs, vendor order splitting, commission deduction (10%), and vendor payout settlements.
- **Atomic Inventory & Checkout**: 15-minute transactional inventory reservations with strict anti-overselling locks.
- **Comprehensive Payments Engine**: Razorpay Sandbox (UPI, Cards, NetBanking) with HMAC-SHA256 signature verification, idempotent webhook replay protection, and Cash on Delivery (COD) workflows.
- **7-Stage Order Lifecycle**: Real-time order tracking (`CONFIRMED` → `PROCESSING` → `SHIPPED` → `OUT_FOR_DELIVERY` → `DELIVERED` → `RETURN_REQUESTED` → `RETURNED`).
- **GST-Compliant Tax Invoices**: Dynamic invoice generation with CGST, SGST, IGST calculations and HSN codes.
- **Role-Based Access Control (RBAC)**: Supabase JWT authentication supporting Customer, Vendor, and Admin roles.
- **Admin Management Desk**: Vendor onboarding approvals/rejections, coupon lifecycle management, and financial settlements.

---

## 🛠️ Technology Stack

- **Framework**: FastAPI (Python 3.11+)
- **ORM / Database**: SQLAlchemy 2.0 Async + asyncpg / SQLite (aiosqlite for testing)
- **Database Engine**: PostgreSQL 15+ / Supabase
- **Migrations**: Alembic
- **Testing**: Pytest, pytest-asyncio, HTTPX
- **Containerization**: Docker, Render Blueprint (`render.yaml`)

---

## 📦 Directory Structure

```
backend/
├── app/
│   ├── api/v1/          # REST API endpoints (Catalog, Cart, Checkout, Orders, Vendors, Admin)
│   ├── core/            # Database engine, config settings, security & JWT utilities
│   ├── dependencies/    # FastAPI dependency injections (DB sessions, auth & RBAC)
│   ├── models/          # 32 SQLAlchemy ORM models
│   ├── schemas/         # Pydantic v2 request & response schemas
│   └── services/        # Business logic (Checkout, Settlements, Invoices, Orders)
├── alembic/             # Database migration versions
├── scripts/             # Data seeding & setup scripts
├── tests/               # 72 comprehensive end-to-end and unit test suites
├── Dockerfile           # Production container configuration
├── render.yaml          # Render deployment blueprint
└── requirements.txt     # Python project dependencies
```

---

## ⚙️ Quick Start

### 1. Prerequisites
- Python 3.11+
- Virtual Environment (`.venv`)

### 2. Setup Environment
```bash
# Navigate to backend directory
cd backend

# Create virtual environment
python -m venv .venv

# Activate virtual environment
# Windows:
.\.venv\Scripts\activate
# Linux/macOS:
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### 3. Environment Variables
Copy `.env.example` to `.env` and fill in credentials:
```bash
cp .env.example .env
```

### 4. Run Migrations & Seed Catalog
```bash
alembic upgrade head
python scripts/seed_catalog.py
```

### 5. Start Development Server
```bash
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```
Interactive Swagger API Documentation: [http://localhost:8000/docs](http://localhost:8000/docs)

---

## 🧪 Testing

Run the full automated test suite (72 tests covering authentication, concurrency, payment isolation, and settlements):
```bash
pytest tests/ -v
```
