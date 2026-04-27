import sys
import time
import sys
import logging
from datetime import date, timedelta
from pathlib import Path

# Налаштування логування
logging.basicConfig(
    level=logging.DEBUG,
    format='[%(asctime)s] %(levelname)s: %(message)s',
    handlers=[
        logging.StreamHandler(sys.stderr),
        logging.FileHandler('webapp.log', encoding='utf-8')
    ]
)
logger = logging.getLogger(__name__)

import requests
from flask import Flask, jsonify, render_template, request
from werkzeug.exceptions import RequestEntityTooLarge
from werkzeug.utils import secure_filename

# Додаємо корінь проєкту в PYTHONPATH для запуску як скрипта:
# python webapp/app.py
ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from config import (
    ALLOWED_IMAGE_EXTENSIONS,
    BOT_TOKEN,
    COLLEGE_SITE,
    DATABASE_PATH,
    MAIN_ADMIN_ID,
    MAX_CONTENT_LENGTH,
    UPLOAD_FOLDER,
    WEEK_DAYS,
)
from database.db import init_db
from database.models import (
    add_group,
    delete_bell_schedule_image,
    delete_changes_image,
    delete_group,
    delete_lesson,
    delete_schedule_images_by_group,
    get_bell_schedule_image,
    get_changes_image,
    get_group_by_id,
    get_schedule_for_user,
    get_schedule_image_by_group,
    get_student_by_id,
    get_user_by_telegram_id,
    is_admin,
    list_admins,
    list_lessons,
    list_all_telegram_ids,
    list_user_ids_by_course,
    list_user_ids_by_group,
    list_groups,
    list_notifications,
    list_schedule_images,
    list_students,
    create_lesson,
    add_admin,
    set_changes_image,
    set_bell_schedule_image,
    set_user_group,
    upsert_schedule_image_for_group,
    update_lesson,
    update_student,
    upsert_user,
    remove_admin,
)

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = MAX_CONTENT_LENGTH
app.config["UPLOAD_FOLDER"] = str(UPLOAD_FOLDER)

# Ініціалізація БД і директорії upload при старті сервера
logger.info("Starting Flask app initialization...")
logger.info(f"DATABASE_PATH: {DATABASE_PATH}")
try:
    init_db()
    logger.info("Database initialized successfully")
except Exception as e:
    logger.error(f"Failed to initialize database: {e}")

Path(app.config["UPLOAD_FOLDER"]).mkdir(parents=True, exist_ok=True)
logger.info(f"Upload folder created: {app.config['UPLOAD_FOLDER']}")

WEEK_TYPE_LABELS = {
    "numerator": "Чисельник",
    "denominator": "Знаменник",
}
# Тиждень, в який входить ця дата, вважається знаменником.
WEEK_TYPE_BASE_DATE = date(2026, 3, 27)


def _is_allowed_image(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_IMAGE_EXTENSIONS


def _start_of_week(value: date) -> date:
    return value - timedelta(days=value.weekday())


def _get_week_type_info(for_date: date | None = None) -> dict:
    current_date = for_date or date.today()
    base_week_start = _start_of_week(WEEK_TYPE_BASE_DATE)
    current_week_start = _start_of_week(current_date)
    weeks_diff = (current_week_start - base_week_start).days // 7
    is_denominator = weeks_diff % 2 == 0
    current_type = "denominator" if is_denominator else "numerator"
    next_type = "numerator" if is_denominator else "denominator"
    next_switch_date = current_week_start + timedelta(days=7)

    return {
        "current_date": current_date.isoformat(),
        "week_start": current_week_start.isoformat(),
        "week_end": (current_week_start + timedelta(days=6)).isoformat(),
        "current_type": current_type,
        "current_label": WEEK_TYPE_LABELS[current_type],
        "next_type": next_type,
        "next_label": WEEK_TYPE_LABELS[next_type],
        "next_switch_date": next_switch_date.isoformat(),
        "base_week_start": base_week_start.isoformat(),
    }


@app.get("/api/debug/info")
def api_debug_info():
    """Debug endpoint - показує інформацію про запит"""
    return jsonify({
        "telegram_id_from_args": request.args.get("telegram_id"),
        "telegram_id_from_header": request.headers.get("X-Telegram-Id"),
        "all_args": dict(request.args),
        "all_headers": dict(request.headers),
        "user_agent": request.headers.get("User-Agent"),
    })


def _extract_telegram_id() -> int | None:
    """Дістає telegram_id з query/body/form/header."""
    value = request.headers.get("X-Telegram-Id")
    if not value:
        value = request.args.get("telegram_id")
    if value is None and request.is_json:
        value = (request.get_json(silent=True) or {}).get("telegram_id")
    if not value:
        value = request.form.get("telegram_id")

    try:
        return int(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _is_admin(telegram_id: int | None) -> bool:
    try:
        return bool(telegram_id and is_admin(int(telegram_id)))
    except (TypeError, ValueError):
        return False


def _storage_to_fs(path_value: str) -> Path:
    """Конвертує шлях з БД (/static/uploads/.. або абсолютний) у шлях файлової системи."""
    if path_value.startswith("/static/uploads/"):
        filename = path_value.split("/static/uploads/", 1)[1]
        return Path(app.config["UPLOAD_FOLDER"]) / filename
    return Path(path_value)


def _safe_remove_file(path_value: str | None) -> None:
    if not path_value:
        return
    file_path = _storage_to_fs(path_value)
    if file_path.exists():
        file_path.unlink(missing_ok=True)


def _timestamp() -> int:
    return int(time.time())


def _build_schedule_filename(group_id: int, day: str, ext: str) -> str:
    """Формат файлу: groupID_day_timestamp.ext"""
    return f"{group_id}_{day}_{_timestamp()}.{ext}"


def _build_bell_filename(ext: str) -> str:
    return f"bell_schedule_{_timestamp()}.{ext}"


def _build_changes_filename(ext: str) -> str:
    return f"changes_{_timestamp()}.{ext}"


def _build_broadcast_filename(ext: str) -> str:
    return f"broadcast_{_timestamp()}.{ext}"


def _split_name(full_name: str) -> tuple[str, str]:
    parts = (full_name or "").strip().split()
    if not parts:
        return ("", "")
    if len(parts) == 1:
        return (parts[0], "")
    return (parts[0], " ".join(parts[1:]))


def _send_telegram_message(chat_id: int, text: str) -> bool:
    """Надсилає повідомлення через Bot API (для web admin broadcast)."""
    if BOT_TOKEN == "YOUR_BOT_TOKEN":
        return False

    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    try:
        resp = requests.post(url, json={"chat_id": chat_id, "text": text}, timeout=8)
        return resp.ok
    except requests.RequestException:
        return False


def _send_telegram_photo(chat_id: int, image_path: str, caption: str | None = None) -> bool:
    if BOT_TOKEN == "YOUR_BOT_TOKEN":
        return False

    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendPhoto"
    fs_path = _storage_to_fs(image_path)
    if not fs_path.exists():
        return False

    try:
        with fs_path.open("rb") as handle:
            data = {"chat_id": chat_id}
            if caption:
                data["caption"] = caption
            resp = requests.post(url, data=data, files={"photo": handle}, timeout=15)
        return resp.ok
    except requests.RequestException:
        return False


@app.errorhandler(RequestEntityTooLarge)
def file_too_large(_error):
    return jsonify({"ok": False, "error": "file_too_large", "message": "Максимальний розмір файлу: 5MB"}), 413


@app.route("/")
def home_page():
    return render_template("index.html", college_site=COLLEGE_SITE)


@app.route("/schedule")
def schedule_page():
    return render_template("schedule.html")


@app.route("/settings")
def settings_page():
    return render_template("settings.html")


@app.route("/admin")
def admin_page():
    return render_template(
        "admin.html",
        main_admin_id=MAIN_ADMIN_ID,
    )


@app.route("/changes")
def changes_page():
    return render_template("changes.html")


@app.get("/api/me")
def api_me():
    """Реєструє/оновлює користувача на основі даних WebApp."""
    telegram_id = _extract_telegram_id()
    name = request.args.get("name", "Student")
    
    logger.debug(f"[/api/me] telegram_id={telegram_id}, name={name}")
    logger.debug(f"[/api/me] request.args={dict(request.args)}")
    logger.debug(f"[/api/me] X-Telegram-Id header={request.headers.get('X-Telegram-Id')}")

    if not telegram_id:
        logger.error("[/api/me] ERROR: telegram_id not found!")
        return jsonify({"ok": False, "error": "telegram_id required"}), 400

    logger.info(f"[/api/me] Registering user: telegram_id={telegram_id}, name={name}")
    upsert_user(telegram_id=telegram_id, name=name.strip() or "Student")
    user = get_user_by_telegram_id(telegram_id)
    logger.info(f"[/api/me] User registered: {user}")
    return jsonify({"ok": True, "user": user, "is_admin": _is_admin(telegram_id)})


@app.get("/api/groups")
def api_groups():
    return jsonify({"ok": True, "groups": list_groups()})


@app.post("/api/settings/group")
def api_set_group():
    data = request.get_json(silent=True) or {}
    telegram_id = int(data.get("telegram_id", 0) or 0)
    group_id = int(data.get("group_id", 0) or 0)

    if not telegram_id or not group_id:
        return jsonify({"ok": False, "error": "telegram_id and group_id required"}), 400

    if not get_group_by_id(group_id):
        return jsonify({"ok": False, "error": "group not found"}), 404

    updated = set_user_group(telegram_id, group_id)
    if not updated:
        return jsonify({"ok": False, "error": "user not found"}), 404

    return jsonify({"ok": True})


@app.get("/api/schedule")
def api_schedule():
    telegram_id = _extract_telegram_id()

    if not telegram_id:
        return jsonify({"ok": False, "error": "telegram_id required"}), 400

    user = get_user_by_telegram_id(telegram_id)
    if not user:
        return jsonify({"ok": False, "error": "user not found"}), 404
    if not user.get("group_id"):
        return jsonify({"ok": False, "error": "group_not_selected"}), 400

    item = get_schedule_for_user(telegram_id=telegram_id)
    if not item:
        return jsonify({"ok": False, "error": "schedule image not found"}), 404

    return jsonify({"ok": True, "schedule": item, "week_info": _get_week_type_info()})


@app.get("/api/bell_schedule")
def api_bell_schedule():
    item = get_bell_schedule_image()
    if not item:
        return jsonify({"ok": False, "error": "bell schedule not found"}), 404
    return jsonify({"ok": True, "bell_schedule": item})


@app.get("/api/changes")
def api_changes():
    item = get_changes_image()
    if not item:
        return jsonify({"ok": False, "error": "changes not found"}), 404
    return jsonify({"ok": True, "changes": item})


@app.get("/api/week_type")
def api_week_type():
    return jsonify({"ok": True, "week_info": _get_week_type_info()})


@app.get("/admin/schedules")
def admin_list_schedules():
    telegram_id = _extract_telegram_id()
    if not _is_admin(telegram_id):
        return jsonify({"ok": False, "error": "forbidden"}), 403

    return jsonify({"ok": True, "items": list_schedule_images(), "bell": get_bell_schedule_image()})


@app.post("/admin/upload_schedule")
def admin_upload_schedule():
    """Новий endpoint: завантаження фото розкладу занять."""
    telegram_id = _extract_telegram_id()
    if not _is_admin(telegram_id):
        return jsonify({"ok": False, "error": "forbidden"}), 403

    group_id = int(request.form.get("group_id", 0) or 0)
    file = request.files.get("image")

    if not group_id or file is None:
        return jsonify({"ok": False, "error": "group_id and image required"}), 400
    if not get_group_by_id(group_id):
        return jsonify({"ok": False, "error": "group not found"}), 404
    if not _is_allowed_image(file.filename):
        return jsonify({"ok": False, "error": "invalid image type"}), 400

    existing = get_schedule_image_by_group(group_id)
    if existing:
        _safe_remove_file(existing["image_path"])

    ext = secure_filename(file.filename).rsplit(".", 1)[1].lower()
    filename = _build_schedule_filename(group_id, "all", ext)
    save_path = Path(app.config["UPLOAD_FOLDER"]) / filename
    file.save(save_path)

    image_path = f"/static/uploads/{filename}"
    upsert_schedule_image_for_group(group_id=group_id, image_path=image_path)
    return jsonify({"ok": True, "message": "Розклад успішно завантажено", "image_path": image_path})


@app.post("/admin/upload_bell_schedule")
def admin_upload_bell_schedule():
    """Новий endpoint: завантаження фото розкладу дзвінків."""
    telegram_id = _extract_telegram_id()
    if not _is_admin(telegram_id):
        return jsonify({"ok": False, "error": "forbidden"}), 403

    file = request.files.get("image")
    if file is None:
        return jsonify({"ok": False, "error": "image required"}), 400
    if not _is_allowed_image(file.filename):
        return jsonify({"ok": False, "error": "invalid image type"}), 400

    existing = get_bell_schedule_image()
    if existing:
        _safe_remove_file(existing["image_path"])

    ext = secure_filename(file.filename).rsplit(".", 1)[1].lower()
    filename = _build_bell_filename(ext)
    save_path = Path(app.config["UPLOAD_FOLDER"]) / filename
    file.save(save_path)

    image_path = f"/static/uploads/{filename}"
    set_bell_schedule_image(image_path)
    return jsonify({"ok": True, "message": "Розклад дзвінків успішно завантажено", "image_path": image_path})


@app.post("/admin/upload_changes")
def admin_upload_changes():
    telegram_id = _extract_telegram_id()
    if not _is_admin(telegram_id):
        return jsonify({"ok": False, "error": "forbidden"}), 403

    file = request.files.get("image")
    if file is None:
        return jsonify({"ok": False, "error": "image required"}), 400
    if not _is_allowed_image(file.filename):
        return jsonify({"ok": False, "error": "invalid image type"}), 400

    existing = get_changes_image()
    if existing:
        _safe_remove_file(existing["image_path"])

    ext = secure_filename(file.filename).rsplit(".", 1)[1].lower()
    filename = _build_changes_filename(ext)
    save_path = Path(app.config["UPLOAD_FOLDER"]) / filename
    file.save(save_path)

    day_for = (date.today() + timedelta(days=1)).isoformat()
    image_path = f"/static/uploads/{filename}"
    set_changes_image(image_path=image_path, day_for=day_for, created_at=_timestamp())

    # надсилаємо повідомлення про зміни на завтра
    user_ids = list_all_telegram_ids()
    sent = 0
    notify_text = f"Опубліковано зміни на {day_for}. Перевірте у Web App."
    for user_id in user_ids:
        if _send_telegram_message(chat_id=user_id, text=notify_text):
            sent += 1

    return jsonify(
        {
            "ok": True,
            "message": "Зміни успішно завантажено",
            "image_path": image_path,
            "day_for": day_for,
            "sent": sent,
            "total": len(user_ids),
        }
    )


@app.delete("/admin/delete_schedule")
def admin_delete_schedule():
    telegram_id = _extract_telegram_id()
    if not _is_admin(telegram_id):
        return jsonify({"ok": False, "error": "forbidden"}), 403

    data = request.get_json(silent=True) or {}
    group_id = int(data.get("group_id", 0) or 0)

    if not group_id:
        return jsonify({"ok": False, "error": "group_id required"}), 400

    existing = get_schedule_image_by_group(group_id)
    if not existing:
        return jsonify({"ok": False, "error": "schedule not found"}), 404

    _safe_remove_file(existing["image_path"])
    delete_schedule_images_by_group(group_id)
    return jsonify({"ok": True})


@app.delete("/admin/delete_bell_schedule")
def admin_delete_bell_schedule():
    telegram_id = _extract_telegram_id()
    if not _is_admin(telegram_id):
        return jsonify({"ok": False, "error": "forbidden"}), 403

    existing = get_bell_schedule_image()
    if not existing:
        return jsonify({"ok": False, "error": "bell schedule not found"}), 404

    _safe_remove_file(existing["image_path"])
    delete_bell_schedule_image()
    return jsonify({"ok": True})


# Сумісність зі старими маршрутами адмінки
@app.post("/api/admin/schedule/upload")
def compat_admin_upload_schedule():
    return admin_upload_schedule()


@app.delete("/api/admin/schedule")
def compat_admin_delete_schedule():
    return admin_delete_schedule()


@app.post("/api/admin/groups")
def api_admin_add_group():
    telegram_id = _extract_telegram_id()
    if not _is_admin(telegram_id):
        return jsonify({"ok": False, "error": "forbidden"}), 403

    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    if not name:
        return jsonify({"ok": False, "error": "name required"}), 400

    ok = add_group(name)
    if not ok:
        return jsonify({"ok": False, "error": "group already exists or invalid data"}), 400

    return jsonify({"ok": True})


@app.delete("/api/admin/groups/<int:group_id>")
def api_admin_delete_group(group_id: int):
    telegram_id = _extract_telegram_id()
    if not _is_admin(telegram_id):
        return jsonify({"ok": False, "error": "forbidden"}), 403

    ok = delete_group(group_id)
    if not ok:
        return jsonify({"ok": False, "error": "group not found"}), 404

    return jsonify({"ok": True})


@app.post("/api/admin/broadcast")
def api_admin_broadcast():
    telegram_id = _extract_telegram_id()
    if not _is_admin(telegram_id):
        return jsonify({"ok": False, "error": "forbidden"}), 403

    target = None
    group_id = None
    course = None

    if request.files:
        mode = (request.form.get("mode") or "photo_text").strip().lower()
        target = (request.form.get("target") or "all").strip().lower()
        group_id = int(request.form.get("group_id", 0) or 0)
        course = int(request.form.get("course", 0) or 0)
        text = (request.form.get("text") or "").strip()
        file = request.files.get("image")

        if mode in {"photo", "photo_text"} and file is None:
            return jsonify({"ok": False, "error": "image required"}), 400
        if file is not None and not _is_allowed_image(file.filename):
            return jsonify({"ok": False, "error": "invalid image type"}), 400
        if mode == "photo_text" and not text:
            return jsonify({"ok": False, "error": "text required"}), 400

        image_path = None
        if file is not None:
            ext = secure_filename(file.filename).rsplit(".", 1)[1].lower()
            filename = _build_broadcast_filename(ext)
            save_path = Path(app.config["UPLOAD_FOLDER"]) / filename
            file.save(save_path)
            image_path = f"/static/uploads/{filename}"
    else:
        data = request.get_json(silent=True) or {}
        text = (data.get("text") or "").strip()
        if not text:
            return jsonify({"ok": False, "error": "text required"}), 400
        target = (data.get("target") or "all").strip().lower()
        group_id = int(data.get("group_id", 0) or 0)
        course = int(data.get("course", 0) or 0)
        mode = "text"
        image_path = None

    if target == "group":
        if not group_id:
            return jsonify({"ok": False, "error": "group_id required"}), 400
        if not get_group_by_id(group_id):
            return jsonify({"ok": False, "error": "group not found"}), 404
        user_ids = list_user_ids_by_group(group_id)
    elif target == "course":
        if not course:
            return jsonify({"ok": False, "error": "course required"}), 400
        user_ids = list_user_ids_by_course(course)
    else:
        user_ids = list_all_telegram_ids()

    sent = 0
    for user_id in user_ids:
        if mode == "text":
            if _send_telegram_message(chat_id=user_id, text=text):
                sent += 1
        else:
            if image_path and _send_telegram_photo(chat_id=user_id, image_path=image_path, caption=text or None):
                sent += 1

    return jsonify({"ok": True, "sent": sent, "total": len(user_ids)})


@app.post("/api/admins")
def api_add_admin():
    telegram_id = _extract_telegram_id()
    logger.debug(f"[/api/admins POST] Request from telegram_id={telegram_id}")
    
    if telegram_id != MAIN_ADMIN_ID:
        logger.warning(f"[/api/admins POST] Forbidden: {telegram_id} is not main admin")
        return jsonify({"ok": False, "error": "forbidden"}), 403

    data = request.get_json(silent=True) or {}
    new_admin_id = int(data.get("telegram_id", 0) or 0)
    if not new_admin_id:
        logger.error("[/api/admins POST] telegram_id not provided")
        return jsonify({"ok": False, "error": "telegram_id required"}), 400

    logger.info(f"[/api/admins POST] Adding admin: {new_admin_id} (requested by {telegram_id})")
    ok = add_admin(new_admin_id)
    if not ok:
        logger.error(f"[/api/admins POST] Failed to add admin: {new_admin_id}")
        return jsonify({"ok": False, "error": "unable to add admin"}), 500

    logger.info(f"[/api/admins POST] Admin added successfully: {new_admin_id}")
    return jsonify({"ok": True})


@app.get("/api/admins")
def api_list_admins():
    telegram_id = _extract_telegram_id()
    if not _is_admin(telegram_id):
        return jsonify({"ok": False, "error": "forbidden"}), 403

    admin_ids = list_admins()
    items = []
    for admin_id in admin_ids:
        user = get_user_by_telegram_id(admin_id)
        items.append(
            {
                "telegram_id": admin_id,
                "name": (user or {}).get("name") if user else None,
            }
        )
    return jsonify({"ok": True, "admins": items})


@app.delete("/api/admins/<int:admin_id>")
def api_remove_admin(admin_id: int):
    telegram_id = _extract_telegram_id()
    if not _is_admin(telegram_id):
        return jsonify({"ok": False, "error": "forbidden"}), 403

    ok = remove_admin(admin_id, requested_by=telegram_id)
    if not ok:
        if telegram_id != MAIN_ADMIN_ID:
            return jsonify({"ok": False, "error": "only_main_admin_can_remove"}), 403
        return jsonify({"ok": False, "error": "unable to remove admin"}), 500

    return jsonify({"ok": True})


@app.get("/api/students")
def api_list_students():
    telegram_id = _extract_telegram_id()
    if not _is_admin(telegram_id):
        return jsonify({"ok": False, "error": "forbidden"}), 403

    items = []
    for row in list_students():
        first_name, last_name = _split_name(row.get("name") or "")
        items.append(
            {
                "id": row.get("id"),
                "telegram_id": row.get("telegram_id"),
                "first_name": first_name,
                "last_name": last_name,
                "group_id": row.get("group_id"),
                "group_name": row.get("group_name"),
            }
        )
    return jsonify({"ok": True, "students": items})


@app.get("/api/students/<int:student_id>")
def api_get_student(student_id: int):
    telegram_id = _extract_telegram_id()
    if not _is_admin(telegram_id):
        return jsonify({"ok": False, "error": "forbidden"}), 403

    student = get_student_by_id(student_id)
    if not student:
        return jsonify({"ok": False, "error": "student not found"}), 404

    first_name, last_name = _split_name(student.get("name") or "")
    return jsonify(
        {
            "ok": True,
            "student": {
                "id": student.get("id"),
                "telegram_id": student.get("telegram_id"),
                "first_name": first_name,
                "last_name": last_name,
                "group_id": student.get("group_id"),
                "group_name": student.get("group_name"),
            },
        }
    )


@app.put("/api/students/<int:student_id>")
def api_update_student(student_id: int):
    telegram_id = _extract_telegram_id()
    if not _is_admin(telegram_id):
        return jsonify({"ok": False, "error": "forbidden"}), 403

    data = request.get_json(silent=True) or {}
    first_name = (data.get("first_name") or "").strip()
    last_name = (data.get("last_name") or "").strip()
    group_id = int(data.get("group_id", 0) or 0)

    if not first_name or not last_name:
        return jsonify({"ok": False, "error": "first_name and last_name required"}), 400
    if group_id and not get_group_by_id(group_id):
        return jsonify({"ok": False, "error": "group not found"}), 404

    ok = update_student(student_id, first_name, last_name, group_id or None)
    if not ok:
        return jsonify({"ok": False, "error": "student not found"}), 404

    return jsonify({"ok": True})


@app.get("/api/notifications")
def api_list_notifications():
    telegram_id = _extract_telegram_id()
    if not _is_admin(telegram_id):
        return jsonify({"ok": False, "error": "forbidden"}), 403

    limit = int(request.args.get("limit", 50))
    return jsonify({"ok": True, "items": list_notifications(limit=limit)})


@app.get("/api/about")
def api_about():
    return jsonify(
        {
            "ok": True,
            "version": "1.0.0",
            "support": "support@college.app",
            "policy": "https://example.com/policy",
        }
    )


@app.get("/api/lessons")
def api_list_lessons():
    telegram_id = _extract_telegram_id()
    if not _is_admin(telegram_id):
        return jsonify({"ok": False, "error": "forbidden"}), 403

    group_id = int(request.args.get("group_id", 0) or 0)
    day = (request.args.get("day") or "").strip().lower()
    if not group_id or day not in WEEK_DAYS:
        return jsonify({"ok": False, "error": "group_id and valid day required"}), 400

    return jsonify({"ok": True, "items": list_lessons(group_id, day)})


@app.get("/api/lessons/me")
def api_list_lessons_for_user():
    telegram_id = _extract_telegram_id()
    day = (request.args.get("day") or "").strip().lower()

    if not telegram_id:
        return jsonify({"ok": False, "error": "telegram_id required"}), 400
    if day not in WEEK_DAYS:
        return jsonify({"ok": False, "error": "invalid day"}), 400

    user = get_user_by_telegram_id(telegram_id)
    if not user:
        return jsonify({"ok": False, "error": "user not found"}), 404
    if not user.get("group_id"):
        return jsonify({"ok": False, "error": "group_not_selected"}), 400

    return jsonify({"ok": True, "items": list_lessons(int(user["group_id"]), day)})


@app.post("/api/admin/lessons")
def api_create_lesson():
    telegram_id = _extract_telegram_id()
    if not _is_admin(telegram_id):
        return jsonify({"ok": False, "error": "forbidden"}), 403

    data = request.get_json(silent=True) or {}
    group_id = int(data.get("group_id", 0) or 0)
    day = (data.get("day") or "").strip().lower()
    subject = (data.get("subject") or "").strip()
    start_time = (data.get("start_time") or "").strip()
    end_time = (data.get("end_time") or "").strip()
    teacher = (data.get("teacher") or "").strip() or None
    room = (data.get("room") or "").strip() or None

    if not group_id or day not in WEEK_DAYS or not subject or not start_time or not end_time:
        return jsonify({"ok": False, "error": "missing fields"}), 400
    if not get_group_by_id(group_id):
        return jsonify({"ok": False, "error": "group not found"}), 404

    lesson_id = create_lesson(
        group_id=group_id,
        day=day,
        subject=subject,
        start_time=start_time,
        end_time=end_time,
        teacher=teacher,
        room=room,
        created_at=_timestamp(),
    )
    return jsonify({"ok": True, "id": lesson_id})


@app.put("/api/admin/lessons/<int:lesson_id>")
def api_update_lesson(lesson_id: int):
    telegram_id = _extract_telegram_id()
    if not _is_admin(telegram_id):
        return jsonify({"ok": False, "error": "forbidden"}), 403

    data = request.get_json(silent=True) or {}
    subject = (data.get("subject") or "").strip()
    start_time = (data.get("start_time") or "").strip()
    end_time = (data.get("end_time") or "").strip()
    teacher = (data.get("teacher") or "").strip() or None
    room = (data.get("room") or "").strip() or None

    if not subject or not start_time or not end_time:
        return jsonify({"ok": False, "error": "missing fields"}), 400

    ok = update_lesson(lesson_id, subject, start_time, end_time, teacher, room)
    if not ok:
        return jsonify({"ok": False, "error": "lesson not found"}), 404

    return jsonify({"ok": True})


@app.delete("/api/admin/lessons/<int:lesson_id>")
def api_delete_lesson(lesson_id: int):
    telegram_id = _extract_telegram_id()
    if not _is_admin(telegram_id):
        return jsonify({"ok": False, "error": "forbidden"}), 403

    ok = delete_lesson(lesson_id)
    if not ok:
        return jsonify({"ok": False, "error": "lesson not found"}), 404

    return jsonify({"ok": True})


if __name__ == "__main__":
    # Для Telegram Web App використовуйте HTTPS URL (через reverse proxy або ngrok).
    app.run(host="127.0.0.1", port=5000, debug=True)
