
import os
import asyncio
from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart
from aiogram.types import (
    Message, CallbackQuery, InlineKeyboardButton,
    InlineKeyboardMarkup, LabeledPrice, PreCheckoutQuery
)

TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))

bot = Bot(TOKEN)
dp = Dispatcher()

PRODUCTS = {
    "preview": ("🎮 YouTube-превью", 150, "399 ₽"),
    "avatar": ("👑 Аватарка", 120, "299 ₽"),
    "banner": ("🖼 Баннер YouTube", 190, "499 ₽"),
    "bundle": ("💎 Полное оформление", 350, "999 ₽")
}

orders = {}

def main_menu():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🎨 Каталог дизайна", callback_data="catalog")],
        [InlineKeyboardButton(text="📦 Мои заказы", callback_data="orders")],
        [InlineKeyboardButton(text="💬 Поддержка", callback_data="support")]
    ])

@dp.message(CommandStart())
async def start(message: Message):
    await message.answer(
        "👑 KYLE DESIGN\n\n"
        "Добро пожаловать в магазин графического дизайна!\n\n"
        "🎨 Превью для YouTube\n"
        "👑 Аватарки\n"
        "🖼 Баннеры\n"
        "💎 Комплексное оформление\n\n"
        "Выбирай услугу:",
        reply_markup=main_menu()
    )

@dp.callback_query(F.data == "catalog")
async def catalog(call: CallbackQuery):
    buttons = []
    for key, (name, stars, rubles) in PRODUCTS.items():
        buttons.append([InlineKeyboardButton(
            text=f"{name} · {rubles}",
            callback_data=f"product:{key}"
        )])
    await call.message.edit_text(
        "🎨 КАТАЛОГ KYLE DESIGN\n\nВыбери нужную услугу:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons)
    )
    await call.answer()

@dp.callback_query(F.data.startswith("product:"))
async def product(call: CallbackQuery):
    key = call.data.split(":")[1]
    if key not in PRODUCTS:
        await call.answer("Товар не найден", show_alert=True)
        return

    name, stars, rubles = PRODUCTS[key]
    orders[call.from_user.id] = {
        "product": name,
        "stars": stars,
        "step": "description"
    }

    await call.message.answer(
        f"✨ Ты выбрал: {name}\n"
        f"Ориентировочная цена: {rubles}\n\n"
        "Напиши, какой дизайн хочешь получить. "
        "Укажи название канала, цвета и пожелания."
    )
    await call.answer()

@dp.message(F.text)
async def order_details(message: Message):
    user_id = message.from_user.id
    order = orders.get(user_id)

    if not order or order["step"] != "description":
        return

    order["description"] = message.text
    order["step"] = "payment"

    await message.answer(
        "📝 Заявка подготовлена!\n\n"
        f"Услуга: {order['product']}\n"
        f"Описание: {order['description']}\n\n"
        "Для цифровой услуги оплата внутри бота "
        "доступна через Telegram Stars.",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(
                text=f"⭐ Оплатить {order['stars']} Stars",
                callback_data="pay"
            )],
            [InlineKeyboardButton(
                text="Отменить заказ",
                callback_data="cancel"
            )]
        ])
    )

@dp.callback_query(F.data == "pay")
async def pay(call: CallbackQuery):
    order = orders.get(call.from_user.id)
    if not order or order["step"] != "payment":
        await call.answer("Сначала оформи заказ", show_alert=True)
        return

    await bot.send_invoice(
        chat_id=call.from_user.id,
        title=order["product"],
        description="Индивидуальный цифровой дизайн KYLE DESIGN",
        payload=f"kyle:{call.from_user.id}",
        currency="XTR",
        prices=[LabeledPrice(
            label=order["product"],
            amount=order["stars"]
        )],
        provider_token=""
    )
    await call.answer()

@dp.pre_checkout_query()
async def pre_checkout(query: PreCheckoutQuery):
    order = orders.get(query.from_user.id)
    valid = (
        order is not None
        and order["step"] == "payment"
        and query.invoice_payload == f"kyle:{query.from_user.id}"
    )
    await query.answer(ok=valid, error_message=None if valid else "Заказ не найден")

@dp.message(F.successful_payment)
async def successful_payment(message: Message):
    user_id = message.from_user.id
    order = orders.get(user_id)

    if not order or order["step"] != "payment":
        await message.answer("Оплата получена. Свяжись с поддержкой.")
        return

    order["step"] = "paid"

    await message.answer(
        "✅ ОПЛАТА ПОЛУЧЕНА!\n\n"
        "Твой заказ передан в обработку.\n"
        "Спасибо за покупку в KYLE DESIGN 👑"
    )

    if ADMIN_ID:
        await bot.send_message(
            ADMIN_ID,
            "🔔 НОВЫЙ ОПЛАЧЕННЫЙ ЗАКАЗ\n\n"
            f"Клиент: {message.from_user.full_name}\n"
            f"ID: {user_id}\n"
            f"Услуга: {order['product']}\n"
            f"Описание: {order['description']}\n"
            f"Оплата: {order['stars']} Stars"
        )

@dp.callback_query(F.data == "orders")
async def my_orders(call: CallbackQuery):
    order = orders.get(call.from_user.id)
    if order:
        await call.message.answer(
            f"📦 Твой заказ: {order['product']}\n"
            f"Статус: {order['step']}"
        )
    else:
        await call.message.answer("У тебя пока нет заказов.")
    await call.answer()

@dp.callback_query(F.data == "support")
async def support(call: CallbackQuery):
    await call.message.answer(
        "💬 Поддержка KYLE DESIGN\n"
        "Напиши администратору магазина."
    )
    await call.answer()

@dp.callback_query(F.data == "cancel")
async def cancel(call: CallbackQuery):
    orders.pop(call.from_user.id, None)
    await call.message.answer("Заказ отменён.", reply_markup=main_menu())
    await call.answer()

async def main():
    if not TOKEN:
        raise RuntimeError("BOT_TOKEN не задан")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
