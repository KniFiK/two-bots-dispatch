from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from core.config import get_settings
from core.enums import AssignmentRole, AssignmentStatus, OrderStatus, PayoutStatus
from core.models import Assignment, Order, OrderEvent, OrderResponse, Payout


ALLOWED_TRANSITIONS: dict[OrderStatus, set[OrderStatus]] = {
    OrderStatus.DRAFT: {OrderStatus.PENDING_CONFIRM, OrderStatus.CANCELLED},
    OrderStatus.PENDING_CONFIRM: {OrderStatus.PUBLISHED, OrderStatus.CANCELLED},
    OrderStatus.PUBLISHED: {OrderStatus.COLLECTING, OrderStatus.CANCELLED},
    OrderStatus.COLLECTING: {OrderStatus.ASSIGNING, OrderStatus.CANCELLED, OrderStatus.FAILED},
    OrderStatus.ASSIGNING: {OrderStatus.ASSIGNED, OrderStatus.FAILED, OrderStatus.CANCELLED},
    OrderStatus.ASSIGNED: {OrderStatus.EN_ROUTE, OrderStatus.CANCELLED, OrderStatus.FAILED},
    OrderStatus.EN_ROUTE: {OrderStatus.ON_SITE, OrderStatus.FAILED},
    OrderStatus.ON_SITE: {OrderStatus.IN_PROGRESS, OrderStatus.DISPUTE},
    OrderStatus.IN_PROGRESS: {OrderStatus.COMPLETED, OrderStatus.DISPUTE},
    OrderStatus.COMPLETED: {OrderStatus.PAID_OUT, OrderStatus.DISPUTE},
    OrderStatus.PAID_OUT: set(),
    OrderStatus.CANCELLED: set(),
    OrderStatus.FAILED: set(),
    OrderStatus.DISPUTE: {OrderStatus.COMPLETED, OrderStatus.CANCELLED},
}


class OrderService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def transition_status(self, order: Order, to_status: OrderStatus, event_type: str, payload: dict | None = None) -> bool:
        if order.status == to_status:
            return False
        allowed = ALLOWED_TRANSITIONS.get(order.status, set())
        if to_status not in allowed:
            raise ValueError(f"Invalid transition: {order.status} -> {to_status}")
        order.status = to_status
        self.session.add(OrderEvent(order_id=order.id, type=event_type, payload_json=payload or {}))
        await self.session.flush()
        return True

    async def create_payouts_for_completed_order(self, order: Order) -> None:
        q = select(Assignment).where(
            Assignment.order_id == order.id,
            Assignment.status == AssignmentStatus.COMPLETED,
            Assignment.role.in_([AssignmentRole.MAIN, AssignmentRole.COORDINATOR]),
        )
        rows = (await self.session.execute(q)).scalars().all()
        for a in rows:
            exists_q = select(Payout.id).where(Payout.order_id == order.id, Payout.worker_user_id == a.worker_user_id)
            if (await self.session.execute(exists_q)).scalar_one_or_none() is not None:
                continue
            amount = order.worker_rate * order.hours
            self.session.add(
                Payout(
                    order_id=order.id,
                    worker_user_id=a.worker_user_id,
                    amount=amount,
                    status=PayoutStatus.PENDING,
                )
            )

    async def orders_waiting_collection_cutoff(self) -> list[Order]:
        settings = get_settings()
        cutoff = datetime.now(timezone.utc) - timedelta(seconds=settings.collecting_window_seconds)
        q = select(Order).where(Order.status == OrderStatus.COLLECTING, Order.created_at <= cutoff)
        return (await self.session.execute(q)).scalars().all()

    async def assignment_progress(self, order_id: int) -> dict[str, int]:
        responses_count = (
            await self.session.execute(select(func.count()).select_from(OrderResponse).where(OrderResponse.order_id == order_id))
        ).scalar_one_or_none() or 0
        assigned_count = (
            await self.session.execute(select(func.count()).select_from(Assignment).where(Assignment.order_id == order_id))
        ).scalar_one_or_none() or 0
        enroute_count = (
            await self.session.execute(
                select(func.count()).select_from(Assignment).where(
                    Assignment.order_id == order_id,
                    Assignment.status.in_([AssignmentStatus.EN_ROUTE, AssignmentStatus.ON_SITE, AssignmentStatus.COMPLETED]),
                )
            )
        ).scalar_one_or_none() or 0
        return {"responses": responses_count, "assigned": assigned_count, "enroute": enroute_count}
