import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from config import MAIN_ADMIN_ID, DATABASE_PATH


def ensure_db_dir() -> None:
    """Створює директорію БД, якщо вона ще не існує."""
    Path(DATABASE_PATH).parent.mkdir(parents=True, exist_ok=True)


@contextmanager
def get_connection() -> Iterator[sqlite3.Connection]:
    """Контекстний менеджер для безпечної роботи з SQLite."""
    ensure_db_dir()
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    # У SQLite FK вимкнені за замовчуванням, тому вмикаємо їх для кожного підключення.
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db() -> None:
    """Створює таблиці, якщо вони не створені."""
    with get_connection() as conn:
        cursor = conn.cursor()

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS groups (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE NOT NULL
            )
            """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                telegram_id INTEGER UNIQUE NOT NULL,
                name TEXT,
                group_id INTEGER,
                FOREIGN KEY (group_id) REFERENCES groups(id) ON DELETE SET NULL
            )
            """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS admins (
                telegram_id INTEGER PRIMARY KEY
            )
            """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS schedule_images (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                group_id INTEGER NOT NULL,
                day TEXT NOT NULL,
                image_path TEXT NOT NULL,
                UNIQUE(group_id, day),
                FOREIGN KEY (group_id) REFERENCES groups(id) ON DELETE CASCADE
            )
            """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS bell_schedule_image (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                image_path TEXT NOT NULL
            )
            """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS changes_image (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                image_path TEXT NOT NULL,
                day_for TEXT NOT NULL,
                created_at INTEGER NOT NULL
            )
            """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS lessons (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                group_id INTEGER NOT NULL,
                day TEXT NOT NULL,
                subject TEXT NOT NULL,
                start_time TEXT NOT NULL,
                end_time TEXT NOT NULL,
                teacher TEXT,
                room TEXT,
                created_at INTEGER NOT NULL,
                FOREIGN KEY (group_id) REFERENCES groups(id) ON DELETE CASCADE
            )
            """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS notifications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                type TEXT NOT NULL,
                text TEXT NOT NULL,
                created_at INTEGER NOT NULL,
                created_by INTEGER
            )
            """
        )

        cursor.execute("CREATE INDEX IF NOT EXISTS idx_users_tg ON users(telegram_id)")
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_schedule_group_day ON schedule_images(group_id, day)"
        )
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_lessons_group_day ON lessons(group_id, day)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_notifications_created ON notifications(created_at)")

        # Міграційна санація для старих даних, створених коли FK були вимкнені:
        # 1) прибираємо schedule_images без існуючої групи
        # 2) скидaємо users.group_id, якщо група вже видалена
        cursor.execute(
            """
            DELETE FROM schedule_images
            WHERE group_id NOT IN (SELECT id FROM groups)
            """
        )
        cursor.execute(
            """
            UPDATE users
            SET group_id = NULL
            WHERE group_id IS NOT NULL
              AND group_id NOT IN (SELECT id FROM groups)
            """
        )

        # Дозволяємо тільки один запис для bell schedule
        cursor.execute("DELETE FROM bell_schedule_image WHERE id != 1")
        cursor.execute("DELETE FROM changes_image WHERE id != 1")

        # Головний адмін не зберігається в БД, тому прибираємо його з таблиці при ініціалізації
        cursor.execute("DELETE FROM admins WHERE telegram_id = ?", (MAIN_ADMIN_ID,))

        conn.commit()
