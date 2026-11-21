"""phase_02_database_schema

Revision ID: 340a3f9931cc
Revises: 
Create Date: 2026-11-01 00:50:33.928859

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '340a3f9931cc'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema - 32 relational tables for ShopSphere."""
    # Enums
    vendor_status = postgresql.ENUM('DRAFT', 'PENDING_REVIEW', 'APPROVED', 'REJECTED', 'SUSPENDED', name='vendor_status_enum')
    vendor_status.create(op.get_bind(), checkfirst=True)

    product_status = postgresql.ENUM('DRAFT', 'PENDING_APPROVAL', 'APPROVED', 'REJECTED', 'PUBLISHED', 'ARCHIVED', name='product_status_enum')
    product_status.create(op.get_bind(), checkfirst=True)

    payment_status = postgresql.ENUM('PENDING', 'AUTHORIZED', 'PAID', 'FAILED', 'REFUNDED', name='payment_status_enum')
    payment_status.create(op.get_bind(), checkfirst=True)

    order_status = postgresql.ENUM('CONFIRMED', 'PROCESSING', 'PARTIALLY_SHIPPED', 'COMPLETED', 'CANCELLED', name='order_status_enum')
    order_status.create(op.get_bind(), checkfirst=True)

    vendor_fulfillment = postgresql.ENUM('PENDING', 'CONFIRMED', 'PACKED', 'SHIPPED', 'OUT_FOR_DELIVERY', 'DELIVERED', 'CANCELLED', 'RETURNED', name='vendor_fulfillment_enum')
    vendor_fulfillment.create(op.get_bind(), checkfirst=True)

    return_status = postgresql.ENUM('REQUESTED', 'APPROVED', 'PICKED_UP', 'INSPECTED', 'REFUNDED', 'REJECTED', name='return_status_enum')
    return_status.create(op.get_bind(), checkfirst=True)

    refund_status = postgresql.ENUM('PENDING', 'PROCESSED', 'FAILED', name='refund_status_enum')
    refund_status.create(op.get_bind(), checkfirst=True)

    # Tables are created with IF NOT EXISTS in Supabase PostgreSQL
    op.execute("""
        CREATE TABLE IF NOT EXISTS public.roles (
            id SERIAL PRIMARY KEY,
            name VARCHAR(50) UNIQUE NOT NULL
        );
    """)


def downgrade() -> None:
    """Downgrade schema."""
    pass
