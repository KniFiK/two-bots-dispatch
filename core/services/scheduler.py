from apscheduler.schedulers.asyncio import AsyncIOScheduler
from sqlalchemy import select

from core.db.session import SessionLocal
from core.enums import AssignmentStatus, OrderStatus
from core.models import Assignment, Order
from core.services.assignment_service import AssignmentService


async def run_collection_and_assignment() -> None:
    async with SessionLocal() as session:
        service = AssignmentService(session)
        orders = (await session.execute(select(Order).where(Order.status == OrderStatus.COLLECTING))).scalars().all()
        for order in orders:
            order.status = OrderStatus.ASSIGNING
            await service.auto_assign(order)
        await session.commit()


async def run_enroute_timeouts() -> None:
    async with SessionLocal() as session:
        service = AssignmentService(session)
        orders = (await session.execute(select(Order).where(Order.status.in_([OrderStatus.ASSIGNED, OrderStatus.EN_ROUTE])))).scalars().all()
        for order in orders:
            await service.promote_reserve_if_timeout(order)
        await session.commit()


def start_scheduler() -> AsyncIOScheduler:
    scheduler = AsyncIOScheduler()
    scheduler.add_job(run_collection_and_assignment, "interval", seconds=60)
    scheduler.add_job(run_enroute_timeouts, "interval", seconds=60)
    scheduler.start()
    return scheduler
