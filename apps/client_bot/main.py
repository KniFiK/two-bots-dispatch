from __future__ import annotations

import asyncio
from datetime import datetime

from aiogram import Bot, Dispatcher, F, Router
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import KeyboardButton, Message, ReplyKeyboardMarkup
from sqlalchemy import select

from core.config import get_settings
from core.db.session import SessionLocal
from core.enums import OrderCategory, OrderStatus, UserRole
from core.models import Client, Order, User
from core.services.scheduler import start_scheduler
from core.services.tariff import calculate_rates

router = Router()


class OrderCreateStates(StatesGroup):
    category = State()
    address = State()
    datetime_input = State()
    urgent = State()
    people = State()
    hours = State()
    rate = State()
    confirm = State()


def main_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="Создать заявку")],
            [KeyboardButton(text="Мои заявки"), KeyboardButton(text="Связаться с менеджером")],
            [KeyboardButton(text="Правила / Гарантия подмены")],
        ],
        resize_keyboard=True,
    )


@router.message(CommandStart())
async def start(message: Message) -> None:
    async with SessionLocal() as session:
        user = (await session.execute(select(User).where(User.tg_id == message.from_user.id))).scalars().first()
        if user is None:
            user = User(tg_id=message.from_user.id, role=UserRole.CLIENT)
            session.add(user)
            await session.flush()
            session.add(Client(user_id=user.id, name=message.from_user.full_name))
            await session.commit()
    await message.answer("Добро пожаловать в ClientBot", reply_markup=main_keyboard())


@router.message(F.text == "Создать заявку")
async def create_order_start(message: Message, state: FSMContext) -> None:
    await state.clear()
    await state.set_state(OrderCreateStates.category)
    await message.answer("Категория: Грузчики или Разнорабочие?")


@router.message(OrderCreateStates.category)
async def category_step(message: Message, state: FSMContext) -> None:
    cat_map = {"грузчики": OrderCategory.LOADERS, "разнорабочие": OrderCategory.HANDYMAN}
    val = cat_map.get(message.text.lower()) if message.text else None
    if val is None:
        await message.answer("Введите: Грузчики или Разнорабочие")
        return
    await state.update_data(category=val.value)
    await state.set_state(OrderCreateStates.address)
    await message.answer("Введите адрес (и при желании гео позже).")


@router.message(OrderCreateStates.address)
async def address_step(message: Message, state: FSMContext) -> None:
    await state.update_data(address_text=message.text)
    await state.set_state(OrderCreateStates.datetime_input)
    await message.answer("Введите дату и время в формате YYYY-MM-DD HH:MM")


@router.message(OrderCreateStates.datetime_input)
async def dt_step(message: Message, state: FSMContext) -> None:
    try:
        scheduled_at = datetime.strptime(message.text, "%Y-%m-%d %H:%M")
    except Exception:
        await message.answer("Неверный формат")
        return
    await state.update_data(scheduled_at=scheduled_at.isoformat())
    await state.set_state(OrderCreateStates.urgent)
    await message.answer("Срочность: Срочно/Обычная")


@router.message(OrderCreateStates.urgent)
async def urgent_step(message: Message, state: FSMContext) -> None:
    text = (message.text or "").strip().lower()
    await state.update_data(is_urgent=text == "срочно")
    await state.set_state(OrderCreateStates.people)
    await message.answer("Количество людей 1..5")


@router.message(OrderCreateStates.people)
async def people_step(message: Message, state: FSMContext) -> None:
    people = int(message.text)
    if people < 1 or people > 5:
        await message.answer("Допустимо 1..5")
        return
    await state.update_data(people_count=people)
    await state.set_state(OrderCreateStates.hours)
    await message.answer("Количество часов 2..12")


@router.message(OrderCreateStates.hours)
async def hours_step(message: Message, state: FSMContext) -> None:
    hours = int(message.text)
    if hours < 2 or hours > 12:
        await message.answer("Допустимо 2..12")
        return
    await state.update_data(hours=hours)
    await state.set_state(OrderCreateStates.rate)
    await message.answer("Ставка клиента руб/час/чел")


@router.message(OrderCreateStates.rate)
async def rate_step(message: Message, state: FSMContext) -> None:
    client_rate = int(message.text)
    data = await state.get_data()
    try:
        tariff = calculate_rates(data["people_count"], data["hours"], client_rate)
    except ValueError as e:
        await message.answer(str(e))
        return
    await state.update_data(client_rate=client_rate, service_fee_per_hour=tariff.service_fee_per_hour, worker_rate=tariff.worker_rate)
    text = (
        f"Предпросмотр:\nКатегория: {data['category']}\nАдрес: {data['address_text']}\n"
        f"Когда: {data['scheduled_at']}\nЛюдей: {data['people_count']}\nЧасов: {data['hours']}\n"
        f"Ставка: {client_rate}\n[Опубликовать/Отменить]"
    )
    await state.set_state(OrderCreateStates.confirm)
    await message.answer(text)


@router.message(OrderCreateStates.confirm)
async def confirm_step(message: Message, state: FSMContext) -> None:
    if (message.text or "").lower() != "опубликовать":
        await state.clear()
        await message.answer("Отменено", reply_markup=main_keyboard())
        return
    data = await state.get_data()
    async with SessionLocal() as session:
        user = (await session.execute(select(User).where(User.tg_id == message.from_user.id))).scalars().one()
        order = Order(
            client_user_id=user.id,
            category=OrderCategory(data["category"]),
            address_text=data["address_text"],
            scheduled_at=datetime.fromisoformat(data["scheduled_at"]),
            is_urgent=data["is_urgent"],
            people_count=data["people_count"],
            hours=data["hours"],
            client_rate=data["client_rate"],
            service_fee_per_hour=data["service_fee_per_hour"],
            worker_rate=data["worker_rate"],
            status=OrderStatus.COLLECTING,
        )
        session.add(order)
        await session.flush()
        from core.models import OrderEvent
        session.add(OrderEvent(order_id=order.id, type="published", payload_json={}))
        await session.commit()
    await state.clear()
    await message.answer("Заявка опубликована", reply_markup=main_keyboard())


@router.message(F.text == "Мои заявки")
async def my_orders(message: Message) -> None:
    async with SessionLocal() as session:
        user = (await session.execute(select(User).where(User.tg_id == message.from_user.id))).scalars().first()
        if user is None:
            await message.answer("Нет заявок")
            return
        orders = (await session.execute(select(Order).where(Order.client_user_id == user.id).order_by(Order.id.desc()).limit(10))).scalars().all()
    if not orders:
        await message.answer("Пока нет заявок")
        return
    text = "\n".join([f"#{o.id}: {o.status} | {o.people_count} чел | {o.hours} ч" for o in orders])
    await message.answer(text)


@router.message(F.text == "Правила / Гарантия подмены")
async def rules(message: Message) -> None:
    await message.answer("Клиент не выбирает исполнителей. Мы назначаем и делаем подмену при срыве.")


@router.message(F.text == "Связаться с менеджером")
async def manager_contact(message: Message) -> None:
    await message.answer("Менеджер свяжется с вами. Также доступно по /admin для админов.")


async def main() -> None:
    settings = get_settings()
    dp = Dispatcher()
    dp.include_router(router)
    start_scheduler()
    bot = Bot(token=settings.client_bot_token)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
