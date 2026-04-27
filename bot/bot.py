import asyncio
import logging
import sys
from pathlib import Path

from aiogram import Bot, Dispatcher

# Додаємо корінь проєкту в PYTHONPATH для запуску як скрипта:
# python bot/bot.py
ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from bot.handlers.admin import router as admin_router
from bot.handlers.schedule import router as schedule_router
from bot.handlers.settings import router as settings_router
from bot.handlers.start import router as start_router
from config import BOT_TOKEN
from database.db import init_db


async def main() -> None:
    """Точка входу Telegram-бота."""
    if BOT_TOKEN == "YOUR_BOT_TOKEN":
        raise ValueError("Оновіть BOT_TOKEN у config.py")

    logging.basicConfig(level=logging.INFO)

    # Ініціалізація БД перед запуском polling
    init_db()

    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher()

    # Підключення роутерів
    dp.include_router(start_router)
    dp.include_router(settings_router)
    dp.include_router(schedule_router)
    dp.include_router(admin_router)

    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
