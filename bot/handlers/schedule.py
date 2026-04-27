from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from bot.keyboards.main import webapp_keyboard

router = Router(name="schedule")


@router.message(Command("schedule"))
async def open_schedule(message: Message) -> None:
    """Команда-підказка: розклад відкривається в Web App."""
    tg_user = message.from_user
    await message.answer(
        "Розклад доступний у Web App.",
        reply_markup=webapp_keyboard(
            telegram_id=tg_user.id if tg_user else None,
            name=tg_user.full_name if tg_user else "",
            username=tg_user.username if tg_user else "",
        ),
    )
