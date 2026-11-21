import uuid
import datetime
from decimal import Decimal
from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_

from app.models.vendor import Vendor, VendorSettlement, VendorStatusEnum
from app.models.order import VendorOrder, VendorFulfillmentEnum

class SettlementEngine:
    @staticmethod
    async def generate_settlements(
        db: AsyncSession,
        period_start: datetime.datetime,
        period_end: datetime.datetime,
    ) -> List[VendorSettlement]:
        """
        Executes automated commission deduction and vendor payout aggregation.
        Formula:
            GrossSales = sum(VendorOrderSubtotals for completed orders in period)
            MarketplaceCommission = sum(CommissionAmounts) or GrossSales * 0.10
            NetVendorPayable = GrossSales - MarketplaceCommission - Deductions
        """
        vendors_query = select(Vendor).where(Vendor.status == VendorStatusEnum.APPROVED)
        res_v = await db.execute(vendors_query)
        vendors = res_v.scalars().all()

        generated_settlements: List[VendorSettlement] = []

        for vendor in vendors:
            # Query delivered/shipped orders during period
            orders_query = (
                select(VendorOrder)
                .where(
                    and_(
                        VendorOrder.vendor_id == vendor.id,
                        VendorOrder.fulfillment_status.in_([
                            VendorFulfillmentEnum.DELIVERED,
                            VendorFulfillmentEnum.SHIPPED
                        ]),
                        VendorOrder.created_at >= period_start,
                        VendorOrder.created_at <= period_end,
                    )
                )
            )
            res_orders = await db.execute(orders_query)
            orders = res_orders.scalars().all()

            if not orders:
                continue

            gross_sales = sum(float(o.subtotal) for o in orders)
            commission = sum(
                float(o.commission_amount or (float(o.subtotal) * 0.10)) for o in orders
            )
            deductions = 0.0
            net_payable = gross_sales - commission - deductions

            ref_code = f"SET-{vendor.store_slug[:6].upper()}-{period_end.strftime('%Y%m%d')}-{uuid.uuid4().hex[:4].upper()}"

            settlement = VendorSettlement(
                id=uuid.uuid4(),
                vendor_id=vendor.id,
                settlement_reference=ref_code,
                period_start=period_start,
                period_end=period_end,
                gross_sales=Decimal(str(round(gross_sales, 2))),
                marketplace_commission=Decimal(str(round(commission, 2))),
                deductions=Decimal(str(round(deductions, 2))),
                net_payable=Decimal(str(round(net_payable, 2))),
                status="PENDING",
            )
            db.add(settlement)
            generated_settlements.append(settlement)

        await db.commit()
        return generated_settlements
