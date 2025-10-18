"""
Модуль для генерации списков достижений по турнирам
"""

import os
import json
import logging
import re
from typing import List, Dict, Optional, Tuple
from datetime import datetime
from src.tournaments import get_tournaments_list_sorted, get_tournament_participants_filtered
from src.registers import load_ban_list, load_lichess_to_staff_mapping

# Настройка логирования
logger = logging.getLogger(__name__)

# Константы
DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data')
TOURNAMENTS_DIR = os.path.join(DATA_DIR, 'tournaments')

def count_games_played(participant: Dict) -> int:
    """
    Подсчитывает количество сыгранных партий участника
    
    Args:
        participant: Данные участника
        
    Returns:
        int: Количество сыгранных партий
    """
    try:
        # Для swiss турниров используем sheetMin
        sheet_min = participant.get('sheetMin', '')
        if sheet_min:
            # Считаем количество символов в sheetMin (W/L/D/-)
            return len(sheet_min)
        
        # Для arena турниров используем rounds_played
        rounds_played = participant.get('rounds_played', 0)
        if rounds_played:
            return rounds_played
            
        return 0
    except Exception as e:
        logger.warning(f"Ошибка при подсчете партий: {e}")
        return 0

def analyze_tournament_participants(participants: List[Dict], is_open: bool, banned_logins: set, tournament_info: Dict = None) -> Dict[str, List[str]]:
    """
    Анализирует участников турнира и определяет достижения
    
    Args:
        participants: Список участников турнира
        is_open: True если турнир открытый (не junior/middle)
        banned_logins: Множество забаненных логинов
        tournament_info: Информация о турнире
        
    Returns:
        Dict[str, List[str]]: Словарь с логинами для каждого типа достижения
    """
    achievements = {
        'participation': [],
        'third_place': [],
        'second_place': [],
        'first_place': []
    }
    
    if not participants:
        return achievements
    
    # Фильтруем забаненных участников
    eligible_participants = [p for p in participants 
                           if p.get('username', '') not in banned_logins]
    
    logger.info(f"Всего участников: {len(participants)}, после фильтрации банов: {len(eligible_participants)}")
    
    # Определяем призеров (только для open турниров)
    if is_open:
        # Игроки уже приходят с Lichess в правильном порядке мест
        # Просто берем первых 3-х из незабаненных
        if len(eligible_participants) >= 1:
            achievements['first_place'].append(eligible_participants[0].get('username', ''))
        if len(eligible_participants) >= 2:
            achievements['second_place'].append(eligible_participants[1].get('username', ''))
        if len(eligible_participants) >= 3:
            achievements['third_place'].append(eligible_participants[2].get('username', ''))
    
    # Определяем минимальное количество партий для участия
    # Если есть информация о турнире, считаем половину от общего количества туров
    # Иначе используем константу 5
    min_rounds_required = 5  # Fallback константа
    if tournament_info and 'rounds_count' in tournament_info:
        rounds_count = tournament_info.get('rounds_count', 0)
        if rounds_count > 0:
            min_rounds_required = max(1, (rounds_count + 1) // 2)  # Минимум половина туров с округлением вверх, но не меньше 1
            logger.info(f"Турнир: {rounds_count} туров, минимум для участия: {min_rounds_required} партий")
        else:
            logger.info(f"Количество туров не определено, используем константу: {min_rounds_required} партий")
    else:
        logger.info(f"Нет информации о турнире, используем константу: {min_rounds_required} партий")
    
    # Определяем участников (минимум половина партий) - для всех турниров
    for participant in eligible_participants:
        username = participant.get('username', '')
        games_played = count_games_played(participant)
        
        if games_played >= min_rounds_required:
            achievements['participation'].append(username)
    
    return achievements

def get_achievements_by_date(tournament_date: str) -> Optional[Dict[str, List[str]]]:
    """
    Получает списки достижений для турнира по дате
    
    Args:
        tournament_date: Дата турнира в формате YYYY-MM-DD
        
    Returns:
        Optional[Dict[str, List[str]]]: Словарь с логинами для каждого типа достижения или None при ошибке
    """
    logger.info(f"Получение достижений для турнира от {tournament_date}...")
    
    try:
        
        # Загружаем данные
        tournaments = get_tournaments_list_sorted()
        ban_list = load_ban_list()
        lichess_to_staff_mapping = load_lichess_to_staff_mapping()
        
        if not tournaments:
            logger.error("Не удалось получить список турниров")
            return None
        
        # Ищем ВСЕ турниры по дате
        tournaments_on_date = []
        for tournament in tournaments:
            if tournament.get('date') == tournament_date and tournament.get('status') == 'finished':
                tournaments_on_date.append(tournament)
        
        if not tournaments_on_date:
            logger.warning(f"Не найдены завершенные турниры на дату {tournament_date}")
            return None
        
        logger.info(f"Найдено {len(tournaments_on_date)} турниров на дату {tournament_date}")
        
        # Инициализируем общие достижения
        total_achievements = {
            'participation': [],
            'first_place': [],
            'second_place': [],
            'third_place': []
        }
        
        # Список обработанных турниров
        processed_tournaments = []
        
        # Обрабатываем каждый турнир
        for tournament in tournaments_on_date:
            tournament_id = tournament.get('id')
            tournament_name = tournament.get('name', 'Неизвестный турнир')
            is_open = tournament.get('tournament_category') == 'open'
            tournament_type = tournament.get('tournament_type', 'swiss')
            
            logger.info(f"Обрабатываем турнир: {tournament_name} (ID: {tournament_id}, Open: {is_open}, Type: {tournament_type})")
            
            # Пропускаем arena турниры - достижения выдаются только за swiss турниры
            if tournament_type == "arena":
                logger.info(f"Пропускаем турнир типа 'arena' - достижения не выдаются")
                continue
            
            # Добавляем турнир в список обработанных
            processed_tournaments.append(tournament_name)
            
            # Получаем участников турнира
            participants = get_tournament_participants_filtered(
                tournament_id, 
                ban_list=ban_list, 
                lichess_to_staff_mapping=lichess_to_staff_mapping
            )
            
            if not participants:
                logger.warning(f"Не удалось получить участников турнира {tournament_id}")
                continue
            
            # Анализируем участников этого турнира
            tournament_achievements = analyze_tournament_participants(participants, is_open, set(ban_list), tournament)
            
            # Преобразуем lichess логины в staff логины для этого турнира
            for achievement_type, lichess_logins in tournament_achievements.items():
                logger.info(f"  Обрабатываем {achievement_type}: {len(lichess_logins)} lichess логинов")
                for lichess_login in lichess_logins:
                    if lichess_login in lichess_to_staff_mapping:
                        staff_login = lichess_to_staff_mapping[lichess_login].get('staff_login', '')
                        if staff_login:
                            total_achievements[achievement_type].append(staff_login)
                            logger.info(f"    Добавлен {achievement_type}: {lichess_login} -> {staff_login}")
                    else:
                        logger.warning(f"Не найден маппинг для логина: {lichess_login}")
            
            logger.info(f"Достижения для турнира {tournament_name}:")
            logger.info(f"  Участие: {len(tournament_achievements['participation'])}")
            logger.info(f"  3-е место: {len(tournament_achievements['third_place'])}")
            logger.info(f"  2-е место: {len(tournament_achievements['second_place'])}")
            logger.info(f"  1-е место: {len(tournament_achievements['first_place'])}")
        
        # Убираем дубликаты только для участия (человек может участвовать в нескольких турнирах)
        # Для призовых мест оставляем все (человек может занять призовые места в разных турнирах)
        total_achievements['participation'] = list(set(total_achievements['participation']))
        
        logger.info(f"Общие достижения за {tournament_date}:")
        logger.info(f"  Участие: {len(total_achievements['participation'])}")
        logger.info(f"  3-е место: {len(total_achievements['third_place'])}")
        logger.info(f"  2-е место: {len(total_achievements['second_place'])}")
        logger.info(f"  1-е место: {len(total_achievements['first_place'])}")
        
        return {
            'achievements': total_achievements,
            'tournaments': processed_tournaments
        }
        
    except Exception as e:
        logger.error(f"Ошибка при получении достижений для даты {tournament_date}: {e}")
        return None

def format_achievements_for_display(achievements: Dict[str, List[str]], processed_tournaments: List[str] = None) -> str:
    """
    Форматирует достижения для отображения в боте
    
    Args:
        achievements: Словарь с логинами для каждого типа достижения
        
    Returns:
        str: Отформатированный текст
    """
    if not achievements:
        return "❌ Не удалось получить данные о достижениях"
    
    lines = ["🏆 **Списки достижений:**", ""]
    
    # Добавляем список обработанных турниров
    if processed_tournaments:
        lines.append("📋 **Обработанные турниры:**")
        for tournament_name in processed_tournaments:
            lines.append(f"• {tournament_name}")
        lines.append("")
    
    achievement_names = {
        'participation': '🎯 Участие',
        'third_place': '🥉 3-е место',
        'second_place': '🥈 2-е место',
        'first_place': '🥇 1-е место'
    }
    
    for achievement_type, display_name in achievement_names.items():
        staff_logins = achievements.get(achievement_type, [])
        if staff_logins:
            # Объединяем логины через пробел
            logins_text = ' '.join(staff_logins)
            lines.append(f"**{display_name}:**")
            lines.append(f"`{logins_text}`")
            lines.append("")
        else:
            lines.append(f"**{display_name}:** Нет участников")
            lines.append("")
    
    return "\n".join(lines)
