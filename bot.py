
import os
import asyncio
import sqlite3
import uuid

from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart, Command
from aiogram.types import (
    Message,
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    LabeledPrice,
    PreCheckoutQuery
)

TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))

if not TOKEN:
    raise RuntimeError("BOT_TOKEN не задан")

if not ADMIN_ID:
    raise RuntimeError("ADMIN_ID не задан")

bot = Bot(TOKEN)
dp = Dispatcher()

DB = "orders.db"

PRODUCTS = {
    "preview": ("🎮 YouTube-превью", 150),
    "avatar": ("👑 Аватарка", 120),
    "banner": ("🖼 Баннер YouTube", 190),
    "bundle": ("💎 Полное оформление", 350)
}


def db():
    return sqlite3.connect(DB)


def init_db():
    with db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS orders (
                id TEXT PRIMARY KEY,
                user_id INTEGER,
                product TEXT,
                description TEXT,
                stars INTEGER,
                status TEXT
            )
        """)


def main_menu():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(
            text="🎨 Каталог дизайна",
            callback_data="catalog"
        )],
        [InlineKeyboardButton(
            text="📦 Мои заказы",
            callback_data="orders"
        )],
        [InlineKeyboardButton(
            text="💬 Поддержка",
            callback_data="support"
        )]
    ])


@dp.message(CommandStart())
async def start(message: Message):
    await message.answer(
        "👑 KYLE DESIGN\n\n"
        "Добро пожаловать в магазин графического дизайна!\n\n"
        "🎮 Превью для YouTube\n"
        "👑 Аватарки\n"
        "🖼 Баннеры\n"
        "💎 Комплексное оформление\n\n"
        "Выбирай услугу:",
        reply_markup=main_menu()
    )


# ТЕСТ УВЕДОМЛЕНИЙ
@dp.message(Command("testnotify"))
async def test_notify(message: Message):
    if message.from_user.id != ADMIN_ID:
        await message.answer("⛔ Нет доступа.")
        return

    await bot.send_message(
        ADMIN_ID,
        "🔔 ТЕСТОВОЕ УВЕДОМЛЕНИЕ KYLE DESIGN\n\n"
        "✅ Уведомления работают!"
    )

    await message.answer(
        "✅ Тестовое уведомление отправлено!"
    )


@dp.callback_query(F.data == "catalog")
async def catalog(call: CallbackQuery):
    buttons = []

    for key, (name, stars) in PRODUCTS.items():
        buttons.append([
            InlineKeyboardButton(
                text=f"{name} · ⭐ {stars}",
                callback_data=f"product:{key}"
            )
        ])

    await call.message.answer(
        "🎨 КАТАЛОГ KYLE DESIGN\n\nВыбери услугу:",
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=buttons
        )
    )

    await call.answer()


@dp.callback_query(F.data.startswith("product:"))
async def product(call: CallbackQuery):
    key = call.data.split(":")[1]

    if key not in PRODUCTS:
        await call.answer(
            "Товар не найден",
            show_alert=True
        )
        return

    name, stars = PRODUCTS[key]
    order_id = uuid.uuid4().hex

    with db() as conn:
        conn.execute(
            "INSERT INTO orders VALUES (?, ?, ?, ?, ?, ?)",
            (
                order_id,
                call.from_user.id,
                name,
                "",
                stars,
                "description"
            )
        )

    await call.message.answer(
        f"✨ Ты выбрал: {name}\n"
        f"Цена: ⭐ {stars}\n\n"
        "Опиши желаемый дизайн: название канала, "
        "цвета, стиль и пожелания."
    )

    await call.answer()


# ПОЛУЧЕНИЕ ОПИСАНИЯ ЗАКАЗА
@dp.message(F.text)
async def order_details(message: Message):
    with db() as conn:
        row = conn.execute(
            """
            SELECT id, product, stars
            FROM orders
            WHERE user_id = ? AND status = 'description'
            ORDER BY rowid DESC
            LIMIT 1
            """,
            (message.from_user.id,)
        ).fetchone()

        if not row:
            return

        order_id, name, stars = row

        conn.execute(
            """
            UPDATE orders
            SET description = ?, status = 'payment'
            WHERE id = ?
            """,
            (message.text, order_id)
        )

    await message.answer(
        f"📝 Заявка подготовлена!\n\n"
        f"Услуга: {name}\n"
        f"Описание: {message.text}\n\n"
        f"Стоимость: ⭐ {stars}",
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(
                    text=f"⭐ Оплатить {stars} Stars",
                    callback_data=f"pay:{order_id}"
                )],
                [InlineKeyboardButton(
                    text="Отменить заказ",
                    callback_data=f"cancel:{order_id}"
                )]
            ]
        )
    )


# ОПЛАТА TELEGRAM STARS
@dp.callback_query(F.data.startswith("pay:"))
async def pay(call: CallbackQuery):
    order_id = call.data.split(":", 1)[1]

    with db() as conn:
        row = conn.execute(
            """
            SELECT product, stars
            FROM orders
            WHERE id = ? AND user_id = ?
            AND status = 'payment'
            """,
            (order_id, call.from_user.id)
        ).fetchone()

    if not row:
        await call.answer(
            "Заказ не найден или уже оплачен",
            show_alert=True
        )
        return

    name, stars = row

    await bot.send_invoice(
        chat_id=call.from_user.id,
        title=name,
        description="Индивидуальный цифровой дизайн KYLE DESIGN",
        payload=f"kyle:{order_id}",
        currency="XTR",
        prices=[
            LabeledPrice(
                label=name,
                amount=stars
            )
        ],
        provider_token=""
    )

    await call.answer()


@dp.pre_checkout_query()
async def pre_checkout(query: PreCheckoutQuery):
    order_id = query.invoice_payload.replace(
        "kyle:", "",
        1
    )

    with db() as conn:
        row = conn.execute(
            """
            SELECT stars
            FROM orders
            WHERE id = ? AND user_id = ?
            AND status = 'payment'
            """,
            (order_id, query.from_user.id)
        ).fetchone()

    valid = (
        row is not None
        and query.currency == "XTR"
        and query.total_amount == row[0]
    )

    await query.answer(
        ok=valid,
        error_message=(
            None if valid
            else "Заказ не найден или сумма неверна"
        )
    )


# УСПЕШНАЯ ОПЛАТА
@dp.message(F.successful_payment)
async def successful_payment(message: Message):
    payment = message.successful_payment

    order_id = payment.invoice_payload.replace(
        "kyle:", "",
        1
    )

    with db() as conn:
        row = conn.execute(
            """
            SELECT product, description, stars
            FROM orders
            WHERE id = ? AND user_id = ?
            AND status = 'payment'
            """,
            (order_id, message.from_user.id)
        ).fetchone()

        if not row:
            await message.answer(
                "Платёж получен. "
                "Обратись в поддержку для проверки заказа."
            )
            return

        name, description, stars = row

        if (
            payment.currency != "XTR"
            or payment.total_amount != stars
        ):
            await message.answer(
                "Платёж получен, "
                "но требуется ручная проверка."
            )
            return

        conn.execute(
            """
            UPDATE orders
            SET status = 'paid'
            WHERE id = ?
            """,
            (order_id,)
        )

    await message.answer(
        "✅ ОПЛАТА ПОЛУЧЕНА!\n\n"
        "Твой заказ передан в обработку.\n"
        "Спасибо за покупку в KYLE DESIGN 👑"
    )

    await bot.send_message(
        ADMIN_ID,
        "🔔 НОВЫЙ ОПЛАЧЕННЫЙ ЗАКАЗ\n\n"
        f"Клиент: {message.from_user.full_name}\n"
        f"ID: {message.from_user.id}\n"
        f"Услуга: {name}\n"
        f"Описание: {description}\n"
        f"Оплата: {stars} Stars\n"
        f"Заказ: {order_id}"
    )


# МОИ ЗАКАЗЫ
@dp.callback_query(F.data == "orders")
async def my_orders(call: CallbackQuery):
    with db() as conn:
        rows = conn.execute(
            """
            SELECT product, status
            FROM orders
            WHERE user_id = ?
            ORDER BY rowid DESC
            LIMIT 10
            """,
            (call.from_user.id,)
        ).fetchall()

    if not rows:
        await call.message.answer(
            "У тебя пока нет заказов."
        )
    else:
        text = "📦 ТВОИ ЗАКАЗЫ\n\n"

        for name, status in rows:
            text += f"• {name} — {status}\n"

        await call.message.answer(text)

    await call.answer()


# ОТМЕНА ЗАКАЗА
@dp.callback_query(F.data.startswith("cancel:"))
async def cancel(call: CallbackQuery):
    order_id = call.data.split(":", 1)[1]

    with db() as conn:
        conn.execute(
            """
            UPDATE orders
            SET status = 'cancelled'
            WHERE id = ? AND user_id = ?
            AND status IN ('description', 'payment')
            """,
            (order_id, call.from_user.id)
        )

    await call.message.answer(
        "Заказ отменён.",
        reply_markup=main_menu()
    )

    await call.answer()


# ПОДДЕРЖКА
@dp.callback_query(F.data == "support")
async def support(call: CallbackQuery):
    await call.message.answer(
        "💬 Поддержка KYLE DESIGN\n\n"
        "По вопросам заказа напиши администратору."
    )

    await call.answer()


async def main():
    init_db()
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
