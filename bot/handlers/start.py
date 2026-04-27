import asyncio

from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.types import Message

from bot.keyboards.main import webapp_keyboard
from database.models import upsert_user, is_admin

router = Router(name="start")


@router.message(CommandStart())
async def handle_start(message: Message) -> None:
    """Реєструє користувача та показує кнопку Web App з анімацією завантаження."""
    tg_user = message.from_user
    if tg_user is None:
        await message.answer("Не вдалося визначити користувача.")
        return

    display_name = tg_user.full_name or tg_user.username or "Student"
    upsert_user(telegram_id=tg_user.id, name=display_name)

    # Анімоване меню завантаження з більшою затримкою
    loading_message = await message.answer("🔄 Завантаження системи...")
    
    animation_frames = [
        "🔄 Завантаження системи.",
        "⏳ Завантаження системи..",
        "⚙️ Завантаження системи...",
        "⏳ Завантаження системи..",
        "🔄 Завантаження системи.",
        "💫 Готування меню...",
    ]
    
    for frame in animation_frames:
        await asyncio.sleep(1)
        try:
            await loading_message.edit_text(frame)
        except Exception:
            pass
    
    await asyncio.sleep(0.8)
    # Видаляємо повідомлення завантаження
    try:
        await loading_message.delete()
    except Exception:
        pass

    text = "✅ Ви зареєстровані. Відкрийте Web App для роботи з розкладом."
    if is_admin(tg_user.id):
        text += "\n\n👑 У вас є доступ до адмін-панелі."

    await message.answer(
        text,
        reply_markup=webapp_keyboard(
            telegram_id=tg_user.id,
            name=display_name,
            username=tg_user.username or "",
        ),
    )
