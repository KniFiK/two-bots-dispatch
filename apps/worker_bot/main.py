from __future__ import annotations

import asyncio
from datetime import date

from aiogram import Bot, Dispatcher, F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import KeyboardButton, Message, ReplyKeyboardMarkup
from sqlalchemy import select

from core.config import get_settings
from core.db.session import SessionLocal
from core.enums import AssignmentStatus, UserRole, WorkerProfileStatus
from core.models import Assignment, User, Worker
from core.services.strike_service import StrikeService
from core.services.xp import self_employed_bonus_for_newcomer

router = Router()


class WorkerOnboarding(StatesGroup):
    phone = State()
    fio = State()
    dob = State()
    citizenship = State()
    self_employed = State()
    passport = State()
    city = State()
    photo = State()
    skills = State()


def worker_menu() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="Профиль"), KeyboardButton(text="На смене / Не работаю")],
            [KeyboardButton(text="Мои заказы"), KeyboardButton(text="Статистика")],
            [KeyboardButton(text="Самозанятость"), KeyboardButton(text="Поддержка/Менеджер")],
        ],
        resize_keyboard=True,
    )


@router.message(Command("start"))
async def start(message: Message, state: FSMContext) -> None:
    async with SessionLocal() as session:
        user = (await session.execute(select(User).where(User.tg_id == message.from_user.id))).scalars().first()
        if user is None:
            user = User(tg_id=message.from_user.id, role=UserRole.WORKER)
            session.add(user)
            await session.commit()
            await state.set_state(WorkerOnboarding.phone)
            await message.answer("Регистрация: отправьте телефон")
            return
    await message.answer("WorkerBot", reply_markup=worker_menu())


@router.message(WorkerOnboarding.phone)
async def phone_step(message: Message, state: FSMContext) -> None:
    await state.update_data(phone=message.text)
    await state.set_state(WorkerOnboarding.fio)
    await message.answer("ФИО")


@router.message(WorkerOnboarding.fio)
async def fio_step(message: Message, state: FSMContext) -> None:
    await state.update_data(fio=message.text)
    await state.set_state(WorkerOnboarding.dob)
    await message.answer("Дата рождения YYYY-MM-DD")


@router.message(WorkerOnboarding.dob)
async def dob_step(message: Message, state: FSMContext) -> None:
    try:
        dob = date.fromisoformat(message.text)
    except ValueError:
        await message.answer("Формат YYYY-MM-DD")
        return
    await state.update_data(dob=dob.isoformat())
    await state.set_state(WorkerOnboarding.citizenship)
    await message.answer("Гражданство (РФ/не РФ)")


@router.message(WorkerOnboarding.citizenship)
async def citizenship_step(message: Message, state: FSMContext) -> None:
    await state.update_data(citizenship=message.text)
    await state.set_state(WorkerOnboarding.self_employed)
    await message.answer("Самозанятый? Да/Нет")


@router.message(WorkerOnboarding.self_employed)
async def self_emp_step(message: Message, state: FSMContext) -> None:
    is_self_employed = (message.text or "").strip().lower() == "да"
    await state.update_data(is_self_employed=is_self_employed)
    await state.set_state(WorkerOnboarding.passport)
    await message.answer("Введите passport_file_id (MVP)")


@router.message(WorkerOnboarding.passport)
async def passport_step(message: Message, state: FSMContext) -> None:
    await state.update_data(passport_file_id=message.text)
    await state.set_state(WorkerOnboarding.city)
    await message.answer("Город (по умолчанию Irkutsk)")


@router.message(WorkerOnboarding.city)
async def city_step(message: Message, state: FSMContext) -> None:
    await state.update_data(city=message.text or "Irkutsk")
    await state.set_state(WorkerOnboarding.photo)
    await message.answer("Введите photo_file_id")


@router.message(WorkerOnboarding.photo)
async def photo_step(message: Message, state: FSMContext) -> None:
    await state.update_data(photo_file_id=message.text)
    await state.set_state(WorkerOnboarding.skills)
    await message.answer("Навыки через запятую: loaders,handyman")


@router.message(WorkerOnboarding.skills)
async def skills_step(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    skills = [s.strip() for s in (message.text or "").split(",") if s.strip()]
    async with SessionLocal() as session:
        user = (await session.execute(select(User).where(User.tg_id == message.from_user.id))).scalars().one()
        xp = self_employed_bonus_for_newcomer(1) if data["is_self_employed"] else 0
        session.add(
            Worker(
                user_id=user.id,
                fio=data["fio"],
                phone=data["phone"],
                dob=date.fromisoformat(data["dob"]),
                citizenship=data["citizenship"],
                city=data["city"] or "Irkutsk",
                photo_file_id=data["photo_file_id"],
                passport_file_id=data["passport_file_id"],
                skills=skills,
                is_self_employed=data["is_self_employed"],
                status=WorkerProfileStatus.ON_REVIEW,
                xp=xp,
            )
        )
        await session.commit()
    await state.clear()
    await message.answer("Анкета отправлена на проверку", reply_markup=worker_menu())


@router.message(F.text == "Профиль")
async def profile(message: Message) -> None:
    async with SessionLocal() as session:
        user = (await session.execute(select(User).where(User.tg_id == message.from_user.id))).scalars().first()
        if user is None:
            await message.answer("Сначала /start")
            return
        worker = (await session.execute(select(Worker).where(Worker.user_id == user.id))).scalars().first()
    if worker is None:
        await message.answer("Профиль не создан")
        return
    await message.answer(f"{worker.fio}\nСтатус: {worker.status}\nУровень: {worker.level}\nXP: {worker.xp}\nРейтинг: {worker.rating_avg}")


@router.message(F.text == "На смене / Не работаю")
async def toggle_shift(message: Message) -> None:
    async with SessionLocal() as session:
        user = (await session.execute(select(User).where(User.tg_id == message.from_user.id))).scalars().one()
        worker = (await session.execute(select(Worker).where(Worker.user_id == user.id))).scalars().one()
        worker.is_on_shift = not worker.is_on_shift
        await session.commit()
    await message.answer("На смене" if worker.is_on_shift else "Не работаю")


@router.message(Command("admin_block"))
async def admin_block(message: Message) -> None:
    settings = get_settings()
    if message.from_user.id not in settings.admin_ids:
        return
    parts = (message.text or "").split()
    if len(parts) < 2:
        await message.answer("Usage: /admin_block <worker_tg_id>")
        return
    worker_tg_id = int(parts[1])
    async with SessionLocal() as session:
        user = (await session.execute(select(User).where(User.tg_id == worker_tg_id))).scalars().first()
        if user is None:
            await message.answer("not found")
            return
        worker = (await session.execute(select(Worker).where(Worker.user_id == user.id))).scalars().one()
        worker.status = WorkerProfileStatus.BLOCKED
        await session.commit()
    await message.answer("blocked")


@router.message(Command("admin_unblock"))
async def admin_unblock(message: Message) -> None:
    settings = get_settings()
    if message.from_user.id not in settings.admin_ids:
        return
    parts = (message.text or "").split()
    if len(parts) < 2:
        await message.answer("Usage: /admin_unblock <worker_tg_id>")
        return
    worker_tg_id = int(parts[1])
    async with SessionLocal() as session:
        user = (await session.execute(select(User).where(User.tg_id == worker_tg_id))).scalars().first()
        if user is None:
            await message.answer("not found")
            return
        service = StrikeService(session)
        await service.mark_penalty_paid_and_unblock(user.id)
        await session.commit()
    await message.answer("unblocked + penalty_paid")


@router.message(F.text == "Мои заказы")
async def my_orders(message: Message) -> None:
    async with SessionLocal() as session:
        user = (await session.execute(select(User).where(User.tg_id == message.from_user.id))).scalars().first()
        if user is None:
            return
        items = (await session.execute(select(Assignment).where(Assignment.worker_user_id == user.id).order_by(Assignment.id.desc()).limit(10))).scalars().all()
    if not items:
        await message.answer("Нет заказов")
        return
    await message.answer("\n".join([f"order#{i.order_id} {i.role} {i.status}" for i in items]))


@router.message(F.text == "Статистика")
async def stats(message: Message) -> None:
    async with SessionLocal() as session:
        user = (await session.execute(select(User).where(User.tg_id == message.from_user.id))).scalars().first()
        worker = (await session.execute(select(Worker).where(Worker.user_id == user.id))).scalars().first()
        completed = (
            await session.execute(
                select(Assignment).where(Assignment.worker_user_id == user.id, Assignment.status == AssignmentStatus.COMPLETED)
            )
        ).scalars().all()
    await message.answer(f"Выполнено: {len(completed)}\nСтрайки(30д): {worker.strikes_count_30d}\nРейтинг: {worker.rating_avg}")


@router.message(F.text == "Самозанятость")
async def self_emp(message: Message) -> None:
    await message.answer("Статус самозанятости изменяется менеджером после проверки документов")


@router.message(F.text == "Поддержка/Менеджер")
async def support(message: Message) -> None:
    await message.answer("Напишите в этот чат, менеджер ответит")


async def main() -> None:
    settings = get_settings()
    bot = Bot(token=settings.worker_bot_token)
    dp = Dispatcher()
    dp.include_router(router)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
