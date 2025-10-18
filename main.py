#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Главный файл Ya Chess Bot
Файл: main.py
"""

import os
import sys
import logging
import re
from datetime import datetime
from dotenv import load_dotenv
from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
from aiogram.types import Message, BotCommand, BotCommandScopeDefault, FSInputFile
import asyncio

# Добавляем путь к модулям
sys.path.append(os.path.join(os.path.dirname(__file__), 'src'))

# Импорты модулей
from src.registers import refresh_mappings
from src.tournaments import download_all_tournaments, download_new_tournaments, get_tournaments_list_for_display
from src.congratulations import generate_tournament_congratulations
from src.achievements import get_achievements_by_date, format_achievements_for_display
from src.seasons import (
    get_seasons_list,
    calculate_season_results,
    build_top30_short_no_header,
)

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Загружаем переменные из .env файла
load_dotenv()

# Инициализация бота
BOT_TOKEN = os.getenv('TELEGRAM_BOT_TOKEN')
if not BOT_TOKEN:
    logger.error("Не установлен TELEGRAM_BOT_TOKEN в переменных окружения")
    sys.exit(1)

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

async def set_bot_commands():
    """
    Устанавливает меню команд для бота
    """
    commands = [
        BotCommand(command="start", description="🚀 Запуск бота"),
        BotCommand(command="help", description="❓ Справка по командам"),
        BotCommand(command="refresh_users", description="👥 Обновить маппинги пользователей"),
        BotCommand(command="download_all_tournaments", description="🏆 Загрузить все турниры"),
        BotCommand(command="download_new_tournaments", description="🆕 Загрузить новые турниры"),
        BotCommand(command="tournaments", description="📋 Показать последние турниры"),
        BotCommand(command="congratulate", description="🏆 Поздравить победителей турнира по ID"),
        BotCommand(command="achievements", description="🎯 Получить списки достижений по дате"),
        BotCommand(command="seasons", description="📅 Показать последние сезоны"),
        BotCommand(command="season_results", description="📎 Краткие результаты сезона по ID"),
    ]
    
    await bot.set_my_commands(commands, BotCommandScopeDefault())
    logger.info("Меню команд бота установлено")

@dp.message(Command("refresh_users"))
async def cmd_refresh_users(message: Message):
    """
    Команда для обновления маппингов пользователей
    """
    logger.info(f"Получена команда /refresh_users от пользователя {message.from_user.id}")
    
    # Отправляем сообщение о начале процесса
    status_message = await message.answer("🔄 Начинаю обновление маппингов пользователей...")
    
    try:
        # Вызываем функцию обновления маппингов
        success = refresh_mappings()
        
        if success:
            await status_message.edit_text("✅ Маппинги пользователей успешно обновлены!")
            logger.info(f"Маппинги обновлены успешно для пользователя {message.from_user.id}")
        else:
            await status_message.edit_text("❌ Ошибка при обновлении маппингов. Проверьте логи.")
            logger.error(f"Ошибка при обновлении маппингов для пользователя {message.from_user.id}")
            
    except Exception as e:
        error_msg = f"❌ Критическая ошибка: {str(e)}"
        await status_message.edit_text(error_msg)
        logger.error(f"Критическая ошибка при обновлении маппингов: {e}")

@dp.message(Command("download_all_tournaments"))
async def cmd_download_all_tournaments(message: Message):
    """
    Команда для загрузки всех завершенных турниров
    """
    logger.info(f"Получена команда /download_all_tournaments от пользователя {message.from_user.id}")
    
    # Отправляем сообщение о начале процесса
    status_message = await message.answer("🏆 Начинаю загрузку всех завершенных турниров...")
    
    try:
        # Вызываем функцию загрузки всех турниров
        success = download_all_tournaments()
        
        if success:
            await status_message.edit_text("✅ Все завершенные турниры успешно загружены!")
            logger.info(f"Все турниры загружены успешно для пользователя {message.from_user.id}")
        else:
            await status_message.edit_text("❌ Ошибка при загрузке турниров. Проверьте логи.")
            logger.error(f"Ошибка при загрузке всех турниров для пользователя {message.from_user.id}")
            
    except Exception as e:
        error_msg = f"❌ Критическая ошибка: {str(e)}"
        await status_message.edit_text(error_msg)
        logger.error(f"Критическая ошибка при загрузке всех турниров: {e}")

@dp.message(Command("download_new_tournaments"))
async def cmd_download_new_tournaments(message: Message):
    """
    Команда для загрузки только новых завершенных турниров
    """
    logger.info(f"Получена команда /download_new_tournaments от пользователя {message.from_user.id}")
    
    # Отправляем сообщение о начале процесса
    status_message = await message.answer("🆕 Начинаю загрузку новых завершенных турниров...")
    
    try:
        # Вызываем функцию загрузки новых турниров
        success = download_new_tournaments()
        
        if success:
            await status_message.edit_text("✅ Новые завершенные турниры успешно загружены!")
            logger.info(f"Новые турниры загружены успешно для пользователя {message.from_user.id}")
        else:
            await status_message.edit_text("❌ Ошибка при загрузке новых турниров. Проверьте логи.")
            logger.error(f"Ошибка при загрузке новых турниров для пользователя {message.from_user.id}")
            
    except Exception as e:
        error_msg = f"❌ Критическая ошибка: {str(e)}"
        await status_message.edit_text(error_msg)
        logger.error(f"Критическая ошибка при загрузке новых турниров: {e}")

@dp.message(Command("tournaments"))
async def cmd_tournaments(message: Message):
    """
    Команда /tournaments - показывает список последних турниров
    """
    logger.info(f"Получена команда /tournaments от пользователя {message.from_user.id}")
    
    await message.answer("📋 Загружаю список последних турниров...")
    
    try:
        tournaments_list = get_tournaments_list_for_display(limit=10)
        
        if tournaments_list:
            await message.answer(tournaments_list, parse_mode="Markdown")
            logger.info(f"Список турниров отправлен пользователю {message.from_user.id}")
        else:
            await message.answer(
                "❌ Не удалось получить список турниров.\n\n"
                "Возможные причины:\n"
                "• Нет завершенных турниров\n"
                "• Ошибка при загрузке данных турниров"
            )
            logger.warning(f"Не удалось получить список турниров для пользователя {message.from_user.id}")
            
    except Exception as e:
        logger.error(f"Ошибка при получении списка турниров: {e}")
        await message.answer(
            f"❌ Произошла ошибка при получении списка турниров:\n\n"
            f"```\n{str(e)}\n```",
            parse_mode="Markdown"
        )

@dp.message(lambda message: message.text and message.text.startswith('/congratulate '))
async def cmd_congratulate_by_id(message: Message):
    """
    Команда /congratulate <tournament_id> - генерирует поздравление для конкретного турнира
    """
    logger.info(f"Получена команда /congratulate от пользователя {message.from_user.id}")
    
    # Извлекаем tournament_id из команды
    match = re.match(r'/congratulate\s+(.+)', message.text)
    if not match:
        await message.answer(
            "❌ Неверный формат команды!\n\n"
            "Используйте: `/congratulate <tournament_id>`\n\n"
            "Пример: `/congratulate cvA7D8pb`\n"
            "Или используйте `/tournaments` для просмотра доступных турниров",
            parse_mode="Markdown"
        )
        return
    
    tournament_id = match.group(1).strip()
    logger.info(f"Запрошено поздравление для турнира: {tournament_id}")
    
    await message.answer(f"🎉 Генерирую поздравление для турнира `{tournament_id}`...", parse_mode="Markdown")
    
    try:
        congratulations_text = generate_tournament_congratulations(tournament_id)
        
        if congratulations_text:
            await message.answer(congratulations_text, parse_mode="Markdown")
            logger.info(f"Поздравление для турнира {tournament_id} отправлено пользователю {message.from_user.id}")
        else:
            await message.answer(
                f"❌ Не удалось сгенерировать поздравление для турнира `{tournament_id}`.\n\n"
                "Возможные причины:\n"
                "• Турнир не найден\n"
                "• Турнир не завершен\n"
                "• Ошибка при загрузке данных турнира\n"
                "• Проблемы с маппингом пользователей\n\n"
                "Проверьте правильность ID или используйте `/tournaments` для просмотра доступных турниров",
                parse_mode="Markdown"
            )
            logger.warning(f"Не удалось сгенерировать поздравление для турнира {tournament_id} пользователю {message.from_user.id}")
            
    except Exception as e:
        logger.error(f"Ошибка при генерации поздравления для турнира {tournament_id}: {e}")
        await message.answer(
            f"❌ Произошла ошибка при генерации поздравления для турнира `{tournament_id}`:\n\n"
            f"```\n{str(e)}\n```",
            parse_mode="Markdown"
        )

@dp.message(lambda message: message.text and message.text.startswith('/achievements '))
async def cmd_achievements_by_date(message: Message):
    """
    Команда /achievements <date> - получает списки достижений по дате турнира
    """
    logger.info(f"Получена команда /achievements от пользователя {message.from_user.id}")
    
    # Извлекаем дату из команды
    match = re.match(r'/achievements\s+(.+)', message.text)
    if not match:
        await message.answer(
            "❌ Неверный формат команды!\n\n"
            "Используйте: `/achievements <дата>`\n\n"
            "Пример: `/achievements 2025-10-15`\n"
            "Формат даты: YYYY-MM-DD",
            parse_mode="Markdown"
        )
        return
    
    tournament_date = match.group(1).strip()
    logger.info(f"Запрошены достижения для турнира от: {tournament_date}")
    
    # Проверяем формат даты
    try:
        datetime.strptime(tournament_date, '%Y-%m-%d')
    except ValueError:
        await message.answer(
            "❌ Неверный формат даты!\n\n"
            "Используйте формат: YYYY-MM-DD\n"
            "Пример: `/achievements 2025-10-15`",
            parse_mode="Markdown"
        )
        return
    
    await message.answer(f"🎯 Получаю списки достижений для турнира от `{tournament_date}`...", parse_mode="Markdown")
    
    try:
        result = get_achievements_by_date(tournament_date)
        
        if result:
            achievements = result['achievements']
            tournaments = result['tournaments']
            achievements_text = format_achievements_for_display(achievements, tournaments)
            await message.answer(achievements_text, parse_mode="Markdown")
            logger.info(f"Списки достижений для {tournament_date} отправлены пользователю {message.from_user.id}")
        else:
            await message.answer(
                f"❌ Не удалось получить достижения для турнира от `{tournament_date}`.\n\n"
                "Возможные причины:\n"
                "• Турнир не найден на эту дату\n"
                "• Турнир не завершен\n"
                "• Турнир типа 'arena' (достижения не выдаются)\n"
                "• Ошибка при загрузке данных\n\n"
                "Используйте `/tournaments` для просмотра доступных дат",
                parse_mode="Markdown"
            )
            logger.warning(f"Не удалось получить достижения для {tournament_date} пользователю {message.from_user.id}")
            
    except Exception as e:
        logger.error(f"Ошибка при получении достижений для {tournament_date}: {e}")
        await message.answer(
            f"❌ Произошла ошибка при получении достижений для `{tournament_date}`:\n\n"
            f"```\n{str(e)}\n```",
            parse_mode="Markdown"
        )

@dp.message(Command("start"))
async def cmd_start(message: Message):
    """
    Команда /start
    """
    await message.answer(
        "🎯 Добро пожаловать в Ya Chess Bot!\n\n"
        "Этот бот помогает управлять данными шахматного клуба Яндекса.\n\n"
        "Используйте /help для просмотра всех доступных команд."
    )

@dp.message(Command("help"))
async def cmd_help(message: Message):
    """
    Команда /help - показывает все доступные команды
    """
    help_text = """
🤖 **Ya Chess Bot - Справка по командам**

**👥 Управление пользователями:**
/refresh_users - Обновить маппинги пользователей из Яндекс форм

**🏆 Управление турнирами:**
/download_all_tournaments - Загрузить все завершенные турниры
/download_new_tournaments - Загрузить только новые завершенные турниры
/tournaments - Показать последние турниры с ID

**🎉 Поздравления:**
/congratulate <id> - Поздравить победителей турнира по ID

**🎯 Достижения:**
/achievements <дата> - Получить списки достижений по дате турнира

**📅 Сезоны:**
/seasons - Показать последние сезоны
/season_results <id> - Отправить краткие результаты сезона (CSV)

**ℹ️ Информация:**
/start - Приветствие и краткая информация
/help - Показать эту справку

**📝 Описание команд:**

• **refresh_users** - Скачивает актуальные данные регистраций из Яндекс форм и создает маппинги между логинами Lichess и внутренними логинами

• **download_all_tournaments** - Загружает информацию о всех завершенных турнирах клуба, включая участников и результаты

• **download_new_tournaments** - Загружает только те завершенные турниры, которые еще не были скачаны ранее

• **tournaments** - Показывает список последних завершенных турниров с именами, датами и ID для удобного выбора

• **congratulate <id>** - Генерирует поздравление для конкретного турнира по его ID. Используйте `/tournaments` для просмотра доступных ID

• **achievements <дата>** - Получает 4 списка достижений для турнира по дате: участие, 3-е место, 2-е место, 1-е место. Формат даты: YYYY-MM-DD. Возвращает staff логины через пробел

Все команды выполняются асинхронно и показывают статус выполнения в реальном времени.
    """
    
    await message.answer(help_text, parse_mode="Markdown")

@dp.message(Command("seasons"))
async def cmd_seasons(message: Message):
    """
    Команда /seasons - список последних сезонов
    """
    try:
        seasons = get_seasons_list(limit=10)
        if not seasons:
            await message.answer("❌ Сезоны не найдены")
            return
        lines = ["📅 **Последние сезоны:**", ""]
        for i, s in enumerate(seasons, 1):
            sid = s.get('id', '')
            name = s.get('name', sid)
            lines.append(f"{i}. {name}")
            lines.append(f"   💬 `/season_results {sid}`")
        await message.answer("\n".join(lines), parse_mode="Markdown")
    except Exception as e:
        logger.error(f"Ошибка при получении сезонов: {e}")
        await message.answer(f"❌ Ошибка: {e}")

@dp.message(lambda m: m.text and m.text.startswith('/season_results '))
async def cmd_season_results(message: Message):
    """
    Команда /season_results <id> - отправляет краткие результаты CSV
    """
    try:
        m = re.match(r'/season_results\s+(.+)', message.text)
        if not m:
            await message.answer("❌ Используйте: /season_results <id>")
            return
        season_id = m.group(1).strip()
        await message.answer(f"📊 Считаю результаты для `{season_id}`...", parse_mode="Markdown")
        short_path = calculate_season_results(season_id)
        if not short_path:
            await message.answer(
                "❌ Не удалось сгенерировать результаты сезона. Проверьте конфиг и турниры.")
            return
        top30_path = build_top30_short_no_header(short_path)
        send_path = top30_path or short_path
        await message.answer_document(FSInputFile(send_path), caption=f"Краткие результаты сезона {season_id}")
    except Exception as e:
        logger.error(f"Ошибка при отправке результатов сезона: {e}")
        await message.answer(f"❌ Ошибка: {e}")

@dp.message()
async def echo_handler(message: Message):
    """
    Обработчик для всех остальных сообщений
    """
    await message.answer(
        "❓ Неизвестная команда!\n\n"
        "Используйте /help для просмотра всех доступных команд.\n"
        "Или /start для приветствия."
    )

async def main():
    """
    Основная функция бота
    """
    logger.info("=" * 50)
    logger.info("YA CHESS BOT - ЗАПУСК")
    logger.info("=" * 50)
    
    try:
        # Устанавливаем меню команд
        await set_bot_commands()
        
        # Запускаем бота
        await dp.start_polling(bot)
    except Exception as e:
        logger.error(f"Ошибка при запуске бота: {e}")
    finally:
        await bot.session.close()

if __name__ == "__main__":
    asyncio.run(main())