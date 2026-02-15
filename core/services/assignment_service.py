from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import and_, desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from core.enums import AssignmentRole, AssignmentStatus, OrderStatus, WorkerProfileStatus
from core.models import Assignment, Order, OrderEvent, OrderResponse, Worker


@dataclass(slots=True)
class CandidateScore:
    worker_user_id: int
    score: float


class AssignmentService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def collect_candidates(self, order: Order) -> list[CandidateScore]:
        q = (
            select(Worker, OrderResponse)
            .join(OrderResponse, OrderResponse.worker_user_id == Worker.user_id)
            .where(
                OrderResponse.order_id == order.id,
                Worker.status == WorkerProfileStatus.VERIFIED,
                Worker.is_on_shift.is_(True),
                Worker.skills.contains([order.category.value]),
            )
        )
        rows = (await self.session.execute(q)).all()
        candidates: list[CandidateScore] = []
        for worker, _ in rows:
            score = (
                worker.level * 0.35
                + worker.reliability_score * 0.3
                + worker.rating_avg * 0.2
                + (1.0 if worker.is_on_shift else 0.0) * 0.1
                + (1.0 if order.category.value in worker.skills else 0.0) * 0.05
            )
            candidates.append(CandidateScore(worker_user_id=worker.user_id, score=score))
        return sorted(candidates, key=lambda c: c.score, reverse=True)

    async def auto_assign(self, order: Order) -> list[Assignment]:
        if order.status not in {OrderStatus.COLLECTING, OrderStatus.ASSIGNING}:
            return []

        candidates = await self.collect_candidates(order)
        if not candidates:
            order.status = OrderStatus.FAILED
            self.session.add(OrderEvent(order_id=order.id, type="auto_assign_failed", payload_json={"reason": "no_candidates"}))
            await self.session.flush()
            return []

        main_slots = 1 if order.people_count == 1 else 2 if order.people_count == 2 else min(3, order.people_count)
        reserve_slots = 1
        selected = candidates[: main_slots + reserve_slots]
        assignments: list[Assignment] = []

        for idx, candidate in enumerate(selected):
            role = AssignmentRole.MAIN if idx < main_slots else AssignmentRole.RESERVE
            if order.people_count >= 3 and idx == 0:
                role = AssignmentRole.COORDINATOR
            assignment = Assignment(order_id=order.id, worker_user_id=candidate.worker_user_id, role=role, status=AssignmentStatus.ASSIGNED)
            self.session.add(assignment)
            assignments.append(assignment)

        order.status = OrderStatus.ASSIGNED
        self.session.add(OrderEvent(order_id=order.id, type="auto_assigned", payload_json={"workers": [a.worker_user_id for a in assignments]}))
        await self.session.flush()
        return assignments

    async def promote_reserve_if_timeout(self, order: Order) -> bool:
        mains_q = select(Assignment).where(
            Assignment.order_id == order.id,
            Assignment.role.in_([AssignmentRole.MAIN, AssignmentRole.COORDINATOR]),
            Assignment.status == AssignmentStatus.ASSIGNED,
        )
        mains = (await self.session.execute(mains_q)).scalars().all()
        if not mains:
            return False
        reserve_q = select(Assignment).where(
            Assignment.order_id == order.id,
            Assignment.role == AssignmentRole.RESERVE,
            Assignment.status == AssignmentStatus.ASSIGNED,
        )
        reserve = (await self.session.execute(reserve_q)).scalars().first()
        if reserve is None:
            return False
        reserve.role = AssignmentRole.MAIN
        self.session.add(OrderEvent(order_id=order.id, type="reserve_promoted", payload_json={"worker_user_id": reserve.worker_user_id}))
        await self.session.flush()
        return True
