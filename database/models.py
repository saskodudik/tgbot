from dataclasses import dataclass
from typing import Optional

from database.db import get_connection
from config import MAIN_ADMIN_ID


@dataclass(slots=True)
class User:
    id: int
    telegram_id: int
    name: str
    group_id: Optional[int]


@dataclass(slots=True)
class Group:
    id: int
    name: str


@dataclass(slots=True)
class ScheduleImage:
    id: int
    group_id: int
    day: str
    image_path: str


def upsert_user(telegram_id: int, name: str) -> None:
    """Створює користувача або оновлює ім'я існуючого."""
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO users (telegram_id, name)
            VALUES (?, ?)
            ON CONFLICT(telegram_id) DO UPDATE SET
                name=excluded.name
            """,
            (telegram_id, name),
        )


def get_user_by_telegram_id(telegram_id: int) -> Optional[dict]:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE telegram_id = ?",
            (telegram_id,),
        ).fetchone()
        return dict(row) if row else None


def set_user_group(telegram_id: int, group_id: int) -> bool:
    with get_connection() as conn:
        cur = conn.execute(
            "UPDATE users SET group_id = ? WHERE telegram_id = ?",
            (group_id, telegram_id),
        )
        return cur.rowcount > 0


def list_groups() -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute("SELECT id, name FROM groups ORDER BY name ASC").fetchall()
        return [dict(r) for r in rows]


def get_group_by_id(group_id: int) -> Optional[dict]:
    with get_connection() as conn:
        row = conn.execute("SELECT id, name FROM groups WHERE id = ?", (group_id,)).fetchone()
        return dict(row) if row else None


def add_group(name: str) -> bool:
    with get_connection() as conn:
        try:
            conn.execute("INSERT INTO groups (name) VALUES (?)", (name.strip(),))
            return True
        except Exception:
            return False


def delete_group(group_id: int) -> bool:
    with get_connection() as conn:
        cur = conn.execute("DELETE FROM groups WHERE id = ?", (group_id,))
        return cur.rowcount > 0


def upsert_schedule_image(group_id: int, day: str, image_path: str) -> None:
    """Додає або оновлює фото розкладу для group_id + day."""
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO schedule_images (group_id, day, image_path)
            VALUES (?, ?, ?)
            ON CONFLICT(group_id, day) DO UPDATE SET
                image_path=excluded.image_path
            """,
            (group_id, day, image_path),
        )


def upsert_schedule_image_for_group(group_id: int, image_path: str) -> None:
    """Додає або оновлює фото розкладу для групи (одне фото на групу)."""
    with get_connection() as conn:
        conn.execute("DELETE FROM schedule_images WHERE group_id = ?", (group_id,))
        conn.execute(
            """
            INSERT INTO schedule_images (group_id, day, image_path)
            VALUES (?, ?, ?)
            """,
            (group_id, "all", image_path),
        )


def delete_schedule_image(group_id: int, day: str) -> bool:
    with get_connection() as conn:
        cur = conn.execute(
            "DELETE FROM schedule_images WHERE group_id = ? AND day = ?",
            (group_id, day),
        )
        return cur.rowcount > 0


def delete_schedule_images_by_group(group_id: int) -> bool:
    with get_connection() as conn:
        cur = conn.execute("DELETE FROM schedule_images WHERE group_id = ?", (group_id,))
        return cur.rowcount > 0


def get_schedule_for_user_day(telegram_id: int, day: str) -> Optional[dict]:
    """Повертає фото розкладу для групи користувача за конкретний день."""
    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT si.id, si.group_id, si.day, si.image_path
            FROM users u
            JOIN schedule_images si ON si.group_id = u.group_id
            WHERE u.telegram_id = ? AND si.day = ?
            """,
            (telegram_id, day),
        ).fetchone()
        return dict(row) if row else None


def get_schedule_for_user(telegram_id: int) -> Optional[dict]:
    """Повертає фото розкладу для групи користувача (одне фото на групу)."""
    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT si.id, si.group_id, si.day, si.image_path
            FROM users u
            JOIN schedule_images si ON si.group_id = u.group_id
            WHERE u.telegram_id = ?
            ORDER BY si.id DESC
            LIMIT 1
            """,
            (telegram_id,),
        ).fetchone()
        return dict(row) if row else None


def get_schedule_image_by_group_day(group_id: int, day: str) -> Optional[dict]:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT id, group_id, day, image_path FROM schedule_images WHERE group_id = ? AND day = ?",
            (group_id, day),
        ).fetchone()
        return dict(row) if row else None


def get_schedule_image_by_group(group_id: int) -> Optional[dict]:
    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT id, group_id, day, image_path
            FROM schedule_images
            WHERE group_id = ?
            ORDER BY id DESC
            LIMIT 1
            """,
            (group_id,),
        ).fetchone()
        return dict(row) if row else None


def list_schedule_images() -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT si.id, si.group_id, si.day, si.image_path, g.name AS group_name
            FROM schedule_images si
            JOIN groups g ON g.id = si.group_id
            ORDER BY g.name ASC, si.day ASC
            """
        ).fetchall()
        return [dict(r) for r in rows]


def set_bell_schedule_image(image_path: str) -> None:
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO bell_schedule_image (id, image_path)
            VALUES (1, ?)
            ON CONFLICT(id) DO UPDATE SET image_path=excluded.image_path
            """,
            (image_path,),
        )


def get_bell_schedule_image() -> Optional[dict]:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT id, image_path FROM bell_schedule_image WHERE id = 1"
        ).fetchone()
        return dict(row) if row else None


def delete_bell_schedule_image() -> bool:
    with get_connection() as conn:
        cur = conn.execute("DELETE FROM bell_schedule_image WHERE id = 1")
        return cur.rowcount > 0


def set_changes_image(image_path: str, day_for: str, created_at: int) -> None:
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO changes_image (id, image_path, day_for, created_at)
            VALUES (1, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                image_path=excluded.image_path,
                day_for=excluded.day_for,
                created_at=excluded.created_at
            """,
            (image_path, day_for, created_at),
        )


def get_changes_image() -> Optional[dict]:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT id, image_path, day_for, created_at FROM changes_image WHERE id = 1"
        ).fetchone()
        return dict(row) if row else None


def delete_changes_image() -> bool:
    with get_connection() as conn:
        cur = conn.execute("DELETE FROM changes_image WHERE id = 1")
        return cur.rowcount > 0


def list_all_telegram_ids() -> list[int]:
    with get_connection() as conn:
        rows = conn.execute("SELECT telegram_id FROM users").fetchall()
        return [int(r["telegram_id"]) for r in rows]


def list_user_ids_by_group(group_id: int) -> list[int]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT telegram_id FROM users WHERE group_id = ?",
            (group_id,),
        ).fetchall()
        return [int(r["telegram_id"]) for r in rows]


def _extract_course_from_group_name(name: str) -> int | None:
    if not name:
        return None
    digits = []
    for ch in name.strip():
        if ch.isdigit():
            digits.append(ch)
        else:
            break
    if not digits:
        return None
    try:
        return int("".join(digits))
    except ValueError:
        return None


def list_user_ids_by_course(course: int) -> list[int]:
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT u.telegram_id, g.name AS group_name
            FROM users u
            JOIN groups g ON g.id = u.group_id
            WHERE u.group_id IS NOT NULL
            """
        ).fetchall()
        result = []
        for row in rows:
            course_num = _extract_course_from_group_name(row["group_name"] or "")
            if course_num == course:
                result.append(int(row["telegram_id"]))
        return result


def is_admin(telegram_id: int) -> bool:
    if telegram_id == MAIN_ADMIN_ID:
        return True
    with get_connection() as conn:
        row = conn.execute(
            "SELECT 1 FROM admins WHERE telegram_id = ?",
            (telegram_id,),
        ).fetchone()
        return bool(row)


def add_admin(telegram_id: int) -> bool:
    if telegram_id == MAIN_ADMIN_ID:
        return True
    with get_connection() as conn:
        try:
            conn.execute("INSERT INTO admins (telegram_id) VALUES (?)", (telegram_id,))
            return True
        except Exception:
            return False


def remove_admin(telegram_id: int, requested_by: int | None = None) -> bool:
    # Тільки головний адмін може видаляти інших адмінів
    if requested_by != MAIN_ADMIN_ID:
        return False
    # Неможливо видалити головного адміна
    if telegram_id == MAIN_ADMIN_ID:
        return False
    
    with get_connection() as conn:
        cur = conn.execute("DELETE FROM admins WHERE telegram_id = ?", (telegram_id,))
        return cur.rowcount > 0


def list_admins() -> list[int]:
    with get_connection() as conn:
        rows = conn.execute("SELECT telegram_id FROM admins ORDER BY telegram_id ASC").fetchall()
        admin_ids = [int(r["telegram_id"]) for r in rows if int(r["telegram_id"]) != MAIN_ADMIN_ID]
        admin_ids.append(MAIN_ADMIN_ID)
        return sorted(set(admin_ids))


def list_students() -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT u.id, u.telegram_id, u.name, u.group_id, g.name AS group_name
            FROM users u
            LEFT JOIN groups g ON g.id = u.group_id
            ORDER BY u.id DESC
            """
        ).fetchall()
        return [dict(r) for r in rows]


def get_student_by_id(student_id: int) -> Optional[dict]:
    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT u.id, u.telegram_id, u.name, u.group_id, g.name AS group_name
            FROM users u
            LEFT JOIN groups g ON g.id = u.group_id
            WHERE u.id = ?
            """,
            (student_id,),
        ).fetchone()
        return dict(row) if row else None


def update_student(student_id: int, first_name: str, last_name: str, group_id: int | None) -> bool:
    full_name = " ".join([first_name.strip(), last_name.strip()]).strip()
    with get_connection() as conn:
        cur = conn.execute(
            "UPDATE users SET name = ?, group_id = ? WHERE id = ?",
            (full_name or "Student", group_id, student_id),
        )
        return cur.rowcount > 0


def list_notifications(limit: int = 50) -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT id, type, text, created_at, created_by
            FROM notifications
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        return [dict(r) for r in rows]


def create_lesson(
    group_id: int,
    day: str,
    subject: str,
    start_time: str,
    end_time: str,
    teacher: str | None,
    room: str | None,
    created_at: int,
) -> int:
    with get_connection() as conn:
        cur = conn.execute(
            """
            INSERT INTO lessons (group_id, day, subject, start_time, end_time, teacher, room, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (group_id, day, subject, start_time, end_time, teacher, room, created_at),
        )
        return int(cur.lastrowid)


def list_lessons(group_id: int, day: str) -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT id, group_id, day, subject, start_time, end_time, teacher, room
            FROM lessons
            WHERE group_id = ? AND day = ?
            ORDER BY start_time ASC
            """,
            (group_id, day),
        ).fetchall()
        return [dict(r) for r in rows]


def update_lesson(
    lesson_id: int,
    subject: str,
    start_time: str,
    end_time: str,
    teacher: str | None,
    room: str | None,
) -> bool:
    with get_connection() as conn:
        cur = conn.execute(
            """
            UPDATE lessons
            SET subject = ?, start_time = ?, end_time = ?, teacher = ?, room = ?
            WHERE id = ?
            """,
            (subject, start_time, end_time, teacher, room, lesson_id),
        )
        return cur.rowcount > 0


def delete_lesson(lesson_id: int) -> bool:
    with get_connection() as conn:
        cur = conn.execute("DELETE FROM lessons WHERE id = ?", (lesson_id,))
        return cur.rowcount > 0
