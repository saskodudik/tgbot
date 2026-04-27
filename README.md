# College Telegram Web App Bot

Production-ready приклад Telegram Web App для коледжу з поділом на bot/webapp/database шари.

## Стек

- Python 3.11+
- aiogram (v3)
- Flask
- SQLite
- HTML/CSS/JavaScript + Telegram WebApp API

## Структура

```text
college_bot/
  bot/
    bot.py
    handlers/
      start.py
      admin.py
      schedule.py
      settings.py
    keyboards/
      main.py
  database/
    db.py
    models.py
  webapp/
    app.py
    templates/
      index.html
      schedule.html
      settings.html
      admin.html
    static/
      css/
        style.css
      js/
        app.js
      uploads/
  data/
  config.py
  requirements.txt
  README.md
```

## 1) Встановлення залежностей

```bash
cd college_bot
python -m venv .venv
# Windows PowerShell
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## 2) Створення бази SQLite

БД створюється автоматично при запуску бота або Flask.

Або вручну:

```bash
cd college_bot
python -c "from database.db import init_db; init_db(); print('DB initialized')"
```

Файл БД: `college_bot/data/college.db`.

## 3) Запуск Flask сервера

```bash
cd college_bot
python -m webapp.app
```

Локальна адреса: `http://127.0.0.1:5000`.

## 4) Запуск Telegram бота

1. В `config.py` встановіть:
   - `BOT_TOKEN = "YOUR_BOT_TOKEN"`
   - `ADMIN_IDS = {123456789, 987654321}` (ваш Telegram user id)
2. Запустіть:

```bash
cd college_bot
python -m bot.bot
```

## 5) Підключення Web App URL

Telegram Web App вимагає HTTPS.

Для локальної розробки:

```bash
ngrok http 5000
```

Потім у `config.py` задайте:

```python
WEBAPP_URL = "https://<your-ngrok-domain>/"
```

Після цього в боті `/start` кнопка `Відкрити Web App` відкриватиме ваш Flask Web App.

## Основні сценарії

- `/start`: реєстрація користувача в таблиці `users` + кнопка відкриття Web App.
- `Налаштування`: вибір групи і збереження `group_id` у `users`.
- `Розклад`: перегляд фото по днях для своєї групи.
- `Адмін` (тільки `ADMIN_IDS`):
  - додати/видалити групу,
  - завантажити/оновити/видалити фото розкладу,
  - масова розсилка всім зареєстрованим користувачам.

## Примітка щодо безпеки

У цьому прикладі ідентифікація користувача в Web App зроблена через `Telegram.WebApp.initDataUnsafe` для простоти інтеграції. Для продакшену рекомендується валідація `initData` підпису Telegram на сервері.
