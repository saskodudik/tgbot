from aiogram import Bot, Router
from aiogram.filters import Command
from aiogram.types import Message

from bot.keyboards.main import webapp_keyboard
from database.models import list_all_telegram_ids, is_admin

router = Router(name="admin")


@router.message(Command("admin"))
async def open_admin(message: Message) -> None:
    """Відкриває адмін-панель тільки для адмінів з БД."""
    if not message.from_user or not is_admin(message.from_user.id):
        await message.answer("Доступ заборонено.")
        return

    tg_user = message.from_user
    await message.answer(
        "Адмін-панель доступна у Web App.",
        reply_markup=webapp_keyboard(
            telegram_id=tg_user.id,
            name=tg_user.full_name,
            username=tg_user.username or "",
        ),
    )


@router.message(Command("broadcast"))
async def broadcast_message(message: Message, bot: Bot) -> None:
    """Масова розсилка через бота: /broadcast Текст повідомлення."""
    if not message.from_user or not is_admin(message.from_user.id):
        await message.answer("Доступ заборонено.")
        return

    parts = message.text.split(maxsplit=1) if message.text else []
    if len(parts) < 2 or not parts[1].strip():
        await message.answer("Використання: /broadcast Ваш текст")
        return

    text = parts[1].strip()
    user_ids = list_all_telegram_ids()

    sent_count = 0
    for tg_id in user_ids:
        try:
            await bot.send_message(chat_id=tg_id, text=text)
            sent_count += 1
        except Exception:
            # Пропускаємо користувачів, яким не вдалося доставити повідомлення.
            continue

    await message.answer(f"Розсилку завершено. Надіслано: {sent_count}/{len(user_ids)}")
