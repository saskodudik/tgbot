import os
from pathlib import Path

# Базова директорія проєкту
BASE_DIR = Path(__file__).resolve().parent

# Telegram
BOT_TOKEN = os.getenv("BOT_TOKEN", "8371674784:AAF_TmR4j6DMVQ-40VCMfHe70_NpCJNg5-Q")

# Головний адмін (НЕ зберігається в БД, має повні права)
MAIN_ADMIN_ID = int(os.getenv("MAIN_ADMIN_ID", "746800822"))

# Flask Web App URL (повинен бути HTTPS у продакшені)
WEBAPP_URL = os.getenv("WEBAPP_URL", "https://convergent-yieldingly-shaunna.ngrok-free.dev")
COLLEGE_SITE = os.getenv("COLLEGE_SITE", "https://peduha2-0.fly.dev/")

# SQLite
DATABASE_PATH = Path(os.getenv("DATABASE_PATH", str(BASE_DIR / "data" / "college.db")))

# Завантаження файлів
UPLOAD_FOLDER = Path(os.getenv("UPLOAD_FOLDER", str(BASE_DIR / "webapp" / "static" / "uploads")))
ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}
MAX_CONTENT_LENGTH = 5 * 1024 * 1024  # 5 MB

# Дні тижня для розкладу
WEEK_DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday"]
WEEK_DAYS_UA = {
    "monday": "Понеділок",
    "tuesday": "Вівторок",
    "wednesday": "Середа",
    "thursday": "Четвер",
    "friday": "П’ятниця",
}
