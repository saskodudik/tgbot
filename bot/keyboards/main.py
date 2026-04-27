from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from aiogram.types import KeyboardButton, ReplyKeyboardMarkup, WebAppInfo

from config import WEBAPP_URL


def _build_webapp_url(telegram_id: int | None = None, name: str = "", username: str = "") -> str:
    """Додає ідентифікаційні query-параметри у Web App URL."""
    parsed = urlparse(WEBAPP_URL)
    query = dict(parse_qsl(parsed.query, keep_blank_values=True))

    if telegram_id:
        query["telegram_id"] = str(telegram_id)
    if name:
        query["name"] = name
    if username:
        query["username"] = username

    new_query = urlencode(query, doseq=True)
    return urlunparse((parsed.scheme, parsed.netloc, parsed.path, parsed.params, new_query, parsed.fragment))


def webapp_keyboard(
    telegram_id: int | None = None,
    name: str = "",
    username: str = "",
) -> ReplyKeyboardMarkup:
    """Кнопка для відкриття Telegram Web App."""
    url = _build_webapp_url(telegram_id=telegram_id, name=name, username=username)
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="Відкрити Web App", web_app=WebAppInfo(url=url))]],
        resize_keyboard=True,
    )
