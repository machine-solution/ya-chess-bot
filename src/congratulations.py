"""
Модуль для формирования поздравлений победителей турниров
"""

import os
import json
import logging
from typing import List, Dict, Optional
from datetime import datetime

# Настройка логирования
logger = logging.getLogger(__name__)

# Константы
DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data')
TOURNAMENTS_DIR = os.path.join(DATA_DIR, 'tournaments')

def format_player_name(player: Dict) -> str:
    """
    Форматирует имя игрока для поздравления в стиле chess/
    
    Args:
        player: Данные игрока
        
    Returns:
        str: Отформатированное имя в формате "Имя **lichess_login** Фамилия"
    """
    username = player.get('username', '')
    full_name = player.get('full_name', '')
    
    if full_name:
        # Если есть полное имя, форматируем как "Имя **login** Фамилия"
        return f"{full_name} **{username}**"
    else:
        # Если нет полного имени, используем только логин
        return f"**{username}**"

def format_place(place: int) -> str:
    """
    Форматирует место для поздравления в стиле chess/
    
    Args:
        place: Место (1, 2, 3, ...)
        
    Returns:
        str: Отформатированное место
    """
    if place == 1:
        return "🏆 Чемпион турнира"
    elif place == 2:
        return "🥈 2-е место"
    elif place == 3:
        return "🥉 3-е место"
    else:
        return f"🏆 {place}-е место"

def generate_tournament_congratulations(tournament_id: str, top_n: int = 3) -> Optional[str]:
    """
    Генерирует поздравление для турнира
    
    Args:
        tournament_id: ID турнира
        top_n: Количество топ-игроков для поздравления
        
    Returns:
        Optional[str]: Текст поздравления или None при ошибке
    """
    logger.info(f"Генерация поздравления для турнира {tournament_id}...")
    
    try:
        # Загружаем данные
        from src.registers import load_ban_list, load_lichess_to_staff_mapping
        ban_list = load_ban_list()
        lichess_to_staff_mapping = load_lichess_to_staff_mapping()
        
        # Загружаем информацию о турнире
        tournament_dir = os.path.join(TOURNAMENTS_DIR, tournament_id)
        basic_info_path = os.path.join(tournament_dir, 'basic_info.json')
        
        if not os.path.exists(basic_info_path):
            logger.error(f"Информация о турнире {tournament_id} не найдена")
            return None
        
        with open(basic_info_path, 'r', encoding='utf-8') as f:
            tournament_info = json.load(f)
        
        tournament_name = tournament_info.get('name', 'Неизвестный турнир')
        tournament_date = tournament_info.get('date', '')
        tournament_type = tournament_info.get('tournament_type', 'swiss')
        tournament_url = tournament_info.get('url', '')
        
        # Получаем победителей
        from src.tournaments import get_tournament_winners
        winners = get_tournament_winners(
            tournament_id, 
            ban_list=ban_list, 
            lichess_to_staff_mapping=lichess_to_staff_mapping,
            top_n=top_n
        )
        
        if not winners:
            logger.warning(f"Нет победителей для турнира {tournament_id}")
            return None
        
        # Формируем поздравление в стиле chess/
        congratulations_lines = [
            f"🥳 **Результаты {tournament_name}** 🥳",
            f"",
        ]
        
        # Добавляем информацию о победителях
        for i, winner in enumerate(winners, 1):
            player_name = format_player_name(winner)
            congratulations_lines.append(f"{format_place(i)} - {player_name}")
            
            # Добавляем пустую строку между победителями (кроме последнего)
            if i < len(winners):
                congratulations_lines.append("")
        
        # Добавляем поздравление
        congratulations_lines.extend([
            "",
            "Поздравляем победителей с отличной игрой 😎",
            "",
        ])
        
        # Добавляем кликабельную ссылку
        if tournament_url:
            congratulations_lines.append(f"[Полные результаты можно посмотреть по ссылке]({tournament_url})")
        else:
            # Fallback если URL нет в данных
            if tournament_type == "arena":
                congratulations_lines.append(f"[Полные результаты можно посмотреть по ссылке](https://lichess.org/tournament/{tournament_id})")
            else:
                congratulations_lines.append(f"[Полные результаты можно посмотреть по ссылке](https://lichess.org/swiss/{tournament_id})")
        
        congratulations_text = "\n".join(congratulations_lines)
        
        logger.info(f"Сгенерировано поздравление для турнира {tournament_id}")
        return congratulations_text
        
    except Exception as e:
        logger.error(f"Ошибка при генерации поздравления для турнира {tournament_id}: {e}")
        return None

def generate_latest_tournament_congratulations() -> Optional[str]:
    """
    Генерирует поздравление для последнего завершенного турнира
    
    Returns:
        Optional[str]: Текст поздравления или None при ошибке
    """
    logger.info("Генерация поздравления для последнего турнира...")
    
    try:
        from src.tournaments import get_tournaments_list_sorted
        
        # Получаем список турниров, отсортированный по дате
        tournaments = get_tournaments_list_sorted()
        
        # Ищем последний завершенный турнир
        latest_tournament = None
        for tournament in tournaments:
            if tournament.get('status') == 'finished':
                latest_tournament = tournament
                break
        
        if not latest_tournament:
            logger.warning("Не найдено завершенных турниров")
            return None
        
        tournament_id = latest_tournament.get('id')
        logger.info(f"Найден последний турнир: {latest_tournament.get('name')} ({tournament_id})")
        
        return generate_tournament_congratulations(tournament_id)
        
    except Exception as e:
        logger.error(f"Ошибка при генерации поздравления для последнего турнира: {e}")
        return None
