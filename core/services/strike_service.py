from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from core.enums import StrikeType, WorkerProfileStatus
from core.models import Strike, Worker


class StrikeService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create_no_show_strike(self, worker_user_id: int, order_id: int | None = None) -> Strike:
        strike = Strike(worker_user_id=worker_user_id, order_id=order_id, type=StrikeType.NO_SHOW)
        self.session.add(strike)
        await self.session.flush()
        await self.recalculate_and_block_if_needed(worker_user_id)
        return strike

    async def recalculate_and_block_if_needed(self, worker_user_id: int) -> int:
        window_start = datetime.now(timezone.utc) - timedelta(days=30)
        q = select(Strike).where(
            Strike.worker_user_id == worker_user_id,
            Strike.type == StrikeType.NO_SHOW,
            Strike.created_at >= window_start,
        )
        strikes = (await self.session.execute(q)).scalars().all()
        count = len(strikes)
        worker = (await self.session.execute(select(Worker).where(Worker.user_id == worker_user_id))).scalars().one()
        worker.strikes_count_30d = count
        if count >= 2:
            worker.status = WorkerProfileStatus.BLOCKED
        await self.session.flush()
        return count

    async def mark_penalty_paid_and_unblock(self, worker_user_id: int) -> None:
        strike = (
            await self.session.execute(
                select(Strike)
                .where(Strike.worker_user_id == worker_user_id, Strike.penalty_paid.is_(False))
                .order_by(Strike.created_at.desc())
            )
        ).scalars().first()
        if strike:
            strike.penalty_paid = True
            strike.resolved_at = datetime.now(timezone.utc)
        worker = (await self.session.execute(select(Worker).where(Worker.user_id == worker_user_id))).scalars().one()
        worker.status = WorkerProfileStatus.VERIFIED
        await self.session.flush()
