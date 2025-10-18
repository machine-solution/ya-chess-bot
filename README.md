# Ya Chess Bot

Telegram бот для шахматного клуба Ya Chess Online.

## Описание

Ya Chess Bot - это автоматизированный бот для управления и мониторинга шахматного клуба "ya-chess-online" на Lichess.org.

## Функциональность

- 🔔 Уведомления о новых турнирах
- 🏆 Автоматические поздравления с результатами
- 📊 Статистика участников и рейтингов
- 🎯 Система достижений и ачивок
- 📈 Мониторинг сезонных рейтингов

## Установка

1. Установите зависимости:
```bash
pip install python-telegram-bot requests beautifulsoup4 pandas
```

2. Установите переменную окружения:
```bash
export TELEGRAM_BOT_TOKEN="your_bot_token_here"
```

3. Запустите бота:
```bash
python main.py
```

## Структура проекта

```
ya_chess_bot/
├── main.py          # Основной файл бота
├── data/            # Папка для данных
└── README.md        # Документация
```

## Интеграция

Бот интегрируется с существующими модулями из папки `chess/`:
- `lichess_utils.py` - работа с Lichess API
- `achievements/` - система достижений
- `seasons/` - расчет рейтингов сезонов
- `utils/` - вспомогательные функции

## Команды бота

- `/start` - Начать работу с ботом
- `/help` - Справка по командам
- `/tournaments` - Список турниров
- `/stats` - Статистика клуба
- `/achievements` - Достижения участников
- `/season` - Рейтинги сезона

## Разработка

Для разработки рекомендуется использовать виртуальное окружение:

```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```
