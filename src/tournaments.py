"""
Модуль для работы с турнирами Lichess
"""

import os
import json
import logging
import requests
import time
from datetime import datetime
from typing import List, Dict, Optional
from bs4 import BeautifulSoup
import re

# Настройка логирования
logger = logging.getLogger(__name__)

# Константы
DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data')
TOURNAMENTS_DIR = os.path.join(DATA_DIR, 'tournaments')
CLUB_ID = "ya-chess-online"  # ID клуба Яндекса на Lichess
SLEEP_TIME = 0.05

def download_all_tournaments() -> bool:
    """
    Скачивает информацию о всех завершенных турнирах клуба
    
    Returns:
        bool: True если загрузка прошла успешно
    """
    logger.info("=" * 60)
    logger.info("ЗАГРУЗКА ВСЕХ ЗАВЕРШЕННЫХ ТУРНИРОВ")
    logger.info("=" * 60)
    
    try:
        # Получаем список всех турниров
        tournaments_list = get_tournaments_list()
        if not tournaments_list:
            logger.error("Не удалось получить список турниров")
            return False
        
        # Фильтруем только завершенные турниры
        finished_tournaments = [t for t in tournaments_list if t.get('status') == 'finished']
        
        logger.info(f"Найдено {len(finished_tournaments)} завершенных турниров")
        
        # Скачиваем детальную информацию по каждому завершенному турниру
        downloaded_count = 0
        for tournament in finished_tournaments:
            tournament_id = tournament.get('id')
            tournament_name = tournament.get('name', 'Unknown')
            
            logger.info(f"Обрабатываю турнир: {tournament_name} ({tournament_id})")
            
            if download_tournament_details(tournament_id, tournament):
                downloaded_count += 1
            else:
                logger.warning(f"Не удалось загрузить турнир {tournament_name}")
        
        logger.info(f"Успешно загружено {downloaded_count} из {len(finished_tournaments)} завершенных турниров")
        logger.info("=" * 60)
        return downloaded_count > 0
        
    except Exception as e:
        logger.error(f"Ошибка при загрузке всех завершенных турниров: {e}")
        return False

def download_new_tournaments() -> bool:
    """
    Скачивает только завершенные турниры, которые еще не загружены
    
    Returns:
        bool: True если загрузка прошла успешно
    """
    logger.info("=" * 60)
    logger.info("ЗАГРУЗКА НОВЫХ ЗАВЕРШЕННЫХ ТУРНИРОВ")
    logger.info("=" * 60)
    
    try:
        # Получаем список всех турниров
        tournaments_list = get_tournaments_list()
        if not tournaments_list:
            logger.error("Не удалось получить список турниров")
            return False
        
        # Получаем список уже загруженных турниров
        downloaded_tournaments = get_downloaded_tournaments()
        
        # Фильтруем только завершенные турниры, которые еще не загружены
        new_finished_tournaments = []
        for tournament in tournaments_list:
            tournament_id = tournament.get('id')
            status = tournament.get('status', '')
            
            # Берем только завершенные турниры, которые еще не загружены
            if status == 'finished' and tournament_id not in downloaded_tournaments:
                new_finished_tournaments.append(tournament)
        
        logger.info(f"Найдено {len(new_finished_tournaments)} новых завершенных турниров для загрузки")
        
        if not new_finished_tournaments:
            logger.info("Нет новых завершенных турниров для загрузки")
            return True
        
        # Скачиваем детальную информацию
        downloaded_count = 0
        for tournament in new_finished_tournaments:
            tournament_id = tournament.get('id')
            tournament_name = tournament.get('name', 'Unknown')
            
            logger.info(f"Обрабатываю турнир: {tournament_name} ({tournament_id})")
            
            if download_tournament_details(tournament_id, tournament):
                downloaded_count += 1
            else:
                logger.warning(f"Не удалось загрузить турнир {tournament_name}")
        
        logger.info(f"Успешно загружено {downloaded_count} из {len(new_finished_tournaments)} новых завершенных турниров")
        logger.info("=" * 60)
        return downloaded_count > 0
        
    except Exception as e:
        logger.error(f"Ошибка при загрузке новых завершенных турниров: {e}")
        return False

def get_tournaments_list() -> List[Dict]:
    """
    Получает список всех турниров клуба
    
    Returns:
        List[Dict]: Список турниров с базовой информацией
    """
    logger.info("Получение списка турниров клуба...")
    
    try:
        # URL страницы турниров клуба
        url = f"https://lichess.org/team/{CLUB_ID}/tournaments"
        
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }
        
        response = requests.get(url, headers=headers, timeout=30)
        response.raise_for_status()
        
        # Парсим HTML
        soup = BeautifulSoup(response.content, 'html.parser')
        
        tournaments = []
        
        # Ищем предстоящие турниры
        upcoming_section = soup.find('div', class_='team-tournaments__next')
        if upcoming_section:
            upcoming_tournaments = extract_tournaments_from_section(upcoming_section, is_upcoming=True)
            tournaments.extend(upcoming_tournaments)
            logger.info(f"Найдено предстоящих турниров: {len(upcoming_tournaments)}")
        
        # Ищем завершенные турниры
        past_section = soup.find('div', class_='team-tournaments__past')
        if past_section:
            past_tournaments = extract_tournaments_from_section(past_section, is_upcoming=False)
            tournaments.extend(past_tournaments)
            logger.info(f"Найдено завершенных турниров: {len(past_tournaments)}")
        
        logger.info(f"Всего найдено {len(tournaments)} турниров")
        return tournaments
        
    except Exception as e:
        logger.error(f"Ошибка при получении списка турниров: {e}")
        return []

def extract_tournaments_from_section(section_elem, is_upcoming: bool = False) -> List[Dict]:
    """
    Извлекает турниры из секции (предстоящие или завершенные)
    
    Args:
        section_elem: BeautifulSoup элемент секции
        is_upcoming: True для предстоящих турниров, False для завершенных
        
    Returns:
        List[Dict]: Список турниров из секции
    """
    tournaments = []
    
    try:
        # Ищем таблицу с турнирами
        table = section_elem.find('table')
        if not table:
            return tournaments
        
        # Ищем все строки таблицы
        rows = table.find_all('tr')
        
        for row in rows:
            try:
                tournament_data = extract_tournament_from_row(row, is_upcoming)
                if tournament_data:
                    tournaments.append(tournament_data)
            except Exception as e:
                logger.error(f"Ошибка при извлечении турнира из строки: {e}")
                continue
        
    except Exception as e:
        logger.error(f"Ошибка при извлечении турниров из секции: {e}")
    
    return tournaments

def extract_tournament_from_row(row_elem, is_upcoming: bool = False) -> Optional[Dict]:
    """
    Извлекает данные турнира из строки таблицы
    
    Args:
        row_elem: BeautifulSoup элемент строки таблицы
        is_upcoming: True для предстоящих турниров, False для завершенных
        
    Returns:
        Dict: Словарь с данными турнира или None при ошибке
    """
    try:
        # Ищем ссылку на турнир
        link_elem = row_elem.find('a')
        if not link_elem:
            return None
        
        href = link_elem.get('href', '')
        
        # Определяем тип турнира и ID по URL
        tournament_type = "unknown"
        tournament_id = None
        
        # Проверяем швейцарские турниры
        swiss_match = re.search(r'/swiss/([a-zA-Z0-9]+)', href)
        if swiss_match:
            tournament_type = "swiss"
            tournament_id = swiss_match.group(1)
        else:
            # Проверяем арены
            arena_match = re.search(r'/tournament/([a-zA-Z0-9]+)', href)
            if arena_match:
                tournament_type = "arena"
                tournament_id = arena_match.group(1)
        
        if not tournament_id:
            return None
        
        # Извлекаем название турнира
        name_elem = link_elem.find('span', class_='name')
        name = name_elem.get_text().strip() if name_elem else "Без названия"
        
        # Извлекаем настройки турнира (время, тип)
        setup_elem = link_elem.find('span', class_='setup')
        setup = setup_elem.get_text().strip() if setup_elem else ""
        
        # Извлекаем информацию о турах
        infos_elem = row_elem.find('td', class_='infos')
        rounds_info = ""
        rounds_count = 0
        if infos_elem:
            rounds_text = infos_elem.get_text()
            rounds_match = re.search(r'(\d+)\s+rounds?\s+Swiss', rounds_text)
            if rounds_match:
                rounds_count = int(rounds_match.group(1))
                rounds_info = f"{rounds_count} rounds Swiss"
            else:
                rounds_info = rounds_text.strip()
        
        # Извлекаем дату проведения
        date_elem = row_elem.find('time')
        date_str = ""
        date_only = ""
        time_only = ""
        if date_elem:
            date_str = date_elem.get('datetime', '')
            # Парсим дату и время отдельно
            if date_str:
                try:
                    from datetime import datetime
                    dt = datetime.fromisoformat(date_str.replace('Z', '+00:00'))
                    date_only = dt.strftime('%Y-%m-%d')
                    time_only = dt.strftime('%H:%M:%S')
                except Exception as e:
                    logger.warning(f"Не удалось распарсить дату {date_str}: {e}")
                    date_only = date_str.split('T')[0] if 'T' in date_str else date_str
                    time_only = ""
        
        # Определяем тип турнира по названию
        name_lower = name.lower()
        if "junior" in name_lower:
            tournament_category = "junior"
            is_open = False
        elif "middle" in name_lower:
            tournament_category = "middle"
            is_open = False
        else:
            tournament_category = "open"
            is_open = True
        
        # Извлекаем количество участников
        participants_elem = row_elem.find('td', class_='text')
        participants_count = 0
        if participants_elem:
            participants_text = participants_elem.get_text().strip()
            try:
                participants_count = int(participants_text)
            except ValueError:
                pass
        
        # Формируем URL в зависимости от типа турнира
        if tournament_type == "swiss":
            url = f"https://lichess.org/swiss/{tournament_id}"
        elif tournament_type == "arena":
            url = f"https://lichess.org/tournament/{tournament_id}"
        else:
            url = href  # Используем оригинальный href
        
        # Определяем статус
        status = "finished" if not is_upcoming else "created"
        
        tournament_data = {
            'id': tournament_id,
            'name': name,
            'setup': setup,
            'rounds': rounds_info,
            'rounds_count': rounds_count,
            'tournament_type': tournament_type,
            'tournament_category': tournament_category,
            'datetime': date_str,
            'date': date_only,
            'is_upcoming': is_upcoming,
            'is_open': is_open,
            'participants_count': participants_count,
            'url': url,
            'status': status
        }
        
        logger.info(f"Извлечен турнир: {name} (ID: {tournament_id}, Type: {tournament_type}, Status: {status})")
        
        return tournament_data
        
    except Exception as e:
        logger.error(f"Ошибка при извлечении данных турнира из строки: {e}")
        return None

def download_tournament_details(tournament_id: str, tournament_info: Dict) -> bool:
    """
    Скачивает детальную информацию о турнире
    
    Args:
        tournament_id: ID турнира
        tournament_info: Базовая информация о турнире
        
    Returns:
        bool: True если загрузка прошла успешно
    """
    logger.info(f"Загрузка деталей турнира {tournament_id}...")
    
    try:
        # Создаем директорию для турнира
        tournament_dir = os.path.join(TOURNAMENTS_DIR, tournament_id)
        os.makedirs(tournament_dir, exist_ok=True)
        
        # Сохраняем базовую информацию
        basic_info_file = os.path.join(tournament_dir, "basic_info.json")
        with open(basic_info_file, 'w', encoding='utf-8') as f:
            json.dump(tournament_info, f, ensure_ascii=False, indent=2)
        
        # Получаем тип турнира из информации
        tournament_type = tournament_info.get('tournament_type', 'swiss')
        
        # Загружаем участников турнира
        participants = get_tournament_participants(tournament_id, tournament_type)
        if not participants:
            logger.error(f"Не удалось загрузить участников турнира {tournament_id}")
            return False
        
        # Сохраняем участников
        participants_file = os.path.join(tournament_dir, "participants.json")
        with open(participants_file, 'w', encoding='utf-8') as f:
            json.dump(participants, f, ensure_ascii=False, indent=2)
        
        logger.info(f"Турнир {tournament_id} успешно загружен")
        return True
        
    except Exception as e:
        logger.error(f"Ошибка при загрузке турнира {tournament_id}: {e}")
        return False

def get_tournament_participants(tournament_id: str, tournament_type: str = "swiss") -> List[Dict]:
    """
    Получает список участников турнира (копия логики из chess/tournament_analysis.py)
    
    Args:
        tournament_id: ID турнира
        tournament_type: Тип турнира (swiss или arena)
        
    Returns:
        List[Dict]: Список участников
    """
    logger.info(f"Загрузка участников турнира {tournament_id} (тип: {tournament_type})...")
    
    try:
        all_participants = []
        page = 1
        
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }
        
        # Определяем URL в зависимости от типа турнира
        if tournament_type == "arena":
            # Для arena турниров используем другой API
            url = f"https://lichess.org/api/tournament/{tournament_id}"
            logger.info(f"  Загружаю данные arena турнира {tournament_id}...")
            response = requests.get(url, headers=headers, timeout=30)
            response.raise_for_status()
            
            data = response.json()
            
            # В arena турнирах участники находятся в 'standing.players'
            standing = data.get('standing', {})
            players = standing.get('players', [])
            
            # Преобразуем в нужный формат
            for player in players:
                # В arena турнирах количество сыгранных партий вычисляется из sheet.scores
                sheet = player.get('sheet', {})
                scores = sheet.get('scores', '')
                rounds_played = len(scores) if scores else 0
                
                participant_data = {
                    'rank': player.get('rank'),
                    'username': player.get('name', ''),  # В arena турнирах имя прямо в объекте
                    'rating': player.get('rating'),
                    'points': player.get('score', 0),  # В arena турнирах используется 'score' вместо 'points'
                    'tie_break': player.get('tieBreak', 0),
                    'provisional': player.get('provisional', False),
                    'rounds_played': rounds_played
                }
                all_participants.append(participant_data)
            
            logger.info(f"  Всего участников в arena турнире: {len(all_participants)}")
            
        else:
            # Для swiss турниров используем пагинацию (логика из chess/tournament_analysis.py)
            while True:
                url = f"https://lichess.org/swiss/{tournament_id}/standing/{page}"
                
                logger.info(f"  Загружаю страницу {page} турнира {tournament_id}...")
                response = requests.get(url, headers=headers, timeout=30)
                response.raise_for_status()
                
                data = response.json()
                players = data.get('players', [])
                
                if not players:
                    break
                
                # Проверяем, что Lichess вернул именно ту страницу, которую мы запросили
                returned_page = data.get('page', 0)
                if returned_page != page:
                    logger.info(f"    Lichess вернул страницу {returned_page} вместо {page}, останавливаемся")
                    break
                
                # Извлекаем участников с текущей страницы
                for player in players:
                    try:
                        user_info = player.get('user', {})
                        username = user_info.get('name', 'Неизвестно')
                        
                        # Основные данные
                        rank = player.get('rank')
                        rating = player.get('rating')
                        points = player.get('points', 0)
                        tie_break = player.get('tieBreak', 0)
                        provisional = player.get('provisional', False)
                        
                        # Подсчитываем количество сыгранных туров
                        sheet_min = player.get('sheetMin', '')
                        rounds_played = 0
                        if sheet_min:
                            round_results = sheet_min.split('|')
                            for result in round_results:
                                if result and result not in ['late', 'absent']:
                                    rounds_played += 1
                        
                        participant_data = {
                            'rank': rank,
                            'username': username,
                            'rating': rating,
                            'points': points,
                            'tie_break': tie_break,
                            'provisional': provisional,
                            'rounds_played': rounds_played
                        }
                        
                        all_participants.append(participant_data)
                        
                    except Exception as e:
                        logger.error(f"Ошибка при парсинге участника: {e}")
                        continue
                
                logger.info(f"    Страница {page}: {len(players)} участников")
                
                page += 1
                time.sleep(SLEEP_TIME)
            
            logger.info(f"  Всего участников в swiss турнире: {len(all_participants)}")
        
        return all_participants
        
    except Exception as e:
        logger.error(f"Ошибка при загрузке участников турнира {tournament_id}: {e}")
        return []

def get_downloaded_tournaments() -> List[str]:
    """
    Получает список ID уже загруженных турниров
    """
    downloaded_ids = []
    if os.path.exists(TOURNAMENTS_DIR):
        for item in os.listdir(TOURNAMENTS_DIR):
            item_path = os.path.join(TOURNAMENTS_DIR, item)
            if os.path.isdir(item_path):
                downloaded_ids.append(item)
    logger.info(f"Найдено {len(downloaded_ids)} уже загруженных турниров")
    return downloaded_ids

def get_tournaments_list_sorted() -> List[Dict]:
    """
    Получает список всех турниров, отсортированный от новых к старым
    
    Returns:
        List[Dict]: Список турниров с полной информацией, отсортированный по дате
    """
    logger.info("Получение отсортированного списка турниров...")
    
    try:
        tournaments_list = get_tournaments_list()
        if not tournaments_list:
            logger.error("Не удалось получить список турниров")
            return []
        
        # Сортируем по дате (от новых к старым)
        sorted_tournaments = sorted(
            tournaments_list, 
            key=lambda x: x.get('datetime', ''), 
            reverse=True
        )
        
        logger.info(f"Получено {len(sorted_tournaments)} турниров, отсортированных по дате")
        return sorted_tournaments
        
    except Exception as e:
        logger.error(f"Ошибка при получении отсортированного списка турниров: {e}")
        return []

def get_tournament_participants_filtered(tournament_id: str, ban_list: List[str] = None, 
                                       lichess_to_staff_mapping: Dict[str, Dict] = None) -> List[Dict]:
    """
    Получает отфильтрованный список участников турнира
    
    Args:
        tournament_id: ID турнира
        ban_list: Список забаненных логинов
        lichess_to_staff_mapping: Маппинг Lichess логинов на данные сотрудников
        
    Returns:
        List[Dict]: Отфильтрованный список участников с дополнительной информацией
    """
    logger.info(f"Получение отфильтрованных участников турнира {tournament_id}...")
    
    try:
        # Загружаем базовую информацию о турнире
        tournament_dir = os.path.join(TOURNAMENTS_DIR, tournament_id)
        basic_info_path = os.path.join(tournament_dir, 'basic_info.json')
        
        if not os.path.exists(basic_info_path):
            logger.error(f"Базовая информация о турнире {tournament_id} не найдена")
            return []
        
        with open(basic_info_path, 'r', encoding='utf-8') as f:
            basic_info = json.load(f)
        
        tournament_type = basic_info.get('tournament_type', 'swiss')
        
        # Получаем участников
        participants = get_tournament_participants(tournament_id, tournament_type)
        if not participants:
            logger.warning(f"Не удалось получить участников турнира {tournament_id}")
            return []
        
        # Фильтруем забаненных
        if ban_list:
            participants = [p for p in participants if p.get('username', '').lower() not in [b.lower() for b in ban_list]]
            logger.info(f"После фильтрации банов: {len(participants)} участников")
        
        # Добавляем информацию о сотрудниках
        if lichess_to_staff_mapping:
            for participant in participants:
                username = participant.get('username', '').lower()
                if username in lichess_to_staff_mapping:
                    staff_info = lichess_to_staff_mapping[username]
                    participant['staff_login'] = staff_info.get('staff_login', '')
                    participant['full_name'] = staff_info.get('full_name', '')
                    participant['is_staff'] = True
                else:
                    participant['staff_login'] = ''
                    participant['full_name'] = ''
                    participant['is_staff'] = False
        
        logger.info(f"Получено {len(participants)} отфильтрованных участников турнира {tournament_id}")
        return participants
        
    except Exception as e:
        logger.error(f"Ошибка при получении отфильтрованных участников турнира {tournament_id}: {e}")
        return []

def get_tournament_winners(tournament_id: str, ban_list: List[str] = None, 
                          lichess_to_staff_mapping: Dict[str, Dict] = None, 
                          top_n: int = 3) -> List[Dict]:
    """
    Получает список победителей турнира (топ N)
    
    Args:
        tournament_id: ID турнира
        ban_list: Список забаненных логинов
        lichess_to_staff_mapping: Маппинг Lichess логинов на данные сотрудников
        top_n: Количество топ-игроков для возврата
        
    Returns:
        List[Dict]: Список победителей с дополнительной информацией
    """
    logger.info(f"Получение топ-{top_n} победителей турнира {tournament_id}...")
    
    try:
        participants = get_tournament_participants_filtered(
            tournament_id, ban_list, lichess_to_staff_mapping
        )
        
        if not participants:
            logger.warning(f"Нет участников для турнира {tournament_id}")
            return []
        
        # Сортируем по очкам (по убыванию)
        winners = sorted(participants, key=lambda x: x.get('points', 0), reverse=True)[:top_n]
        
        logger.info(f"Получено {len(winners)} победителей турнира {tournament_id}")
        return winners
        
    except Exception as e:
        logger.error(f"Ошибка при получении победителей турнира {tournament_id}: {e}")
        return []

def get_tournaments_list_for_display(limit: int = 10) -> Optional[str]:
    """
    Получает список последних турниров для отображения в боте
    
    Args:
        limit: Количество турниров для показа
        
    Returns:
        Optional[str]: Отформатированный список турниров или None при ошибке
    """
    logger.info(f"Получение списка последних {limit} турниров...")
    
    try:
        tournaments = get_tournaments_list_sorted()
        if not tournaments:
            logger.warning("Не найдено турниров")
            return None
        
        # Берем только завершенные турниры
        finished_tournaments = [t for t in tournaments if t.get('status') == 'finished']
        
        if not finished_tournaments:
            logger.warning("Не найдено завершенных турниров")
            return None
        
        # Ограничиваем количество
        tournaments_to_show = finished_tournaments[:limit]
        
        # Формируем список
        lines = [
            f"🏆 **Последние {len(tournaments_to_show)} завершенных турниров:**",
            f""
        ]
        
        for i, tournament in enumerate(tournaments_to_show, 1):
            tournament_name = tournament.get('name', 'Неизвестный турнир')
            tournament_date = tournament.get('date', '')
            tournament_id = tournament.get('id', '')
            tournament_url = tournament.get('url', '')
            
            # Формируем строку с кликабельным ID
            if tournament_url:
                lines.append(f"{i}. **{tournament_name}**")
                lines.append(f"   📅 {tournament_date}")
                lines.append(f"   ID: `{tournament_id}`")
                lines.append(f"   🔗 [Открыть турнир]({tournament_url})")
                lines.append(f"   💬 `/congratulate {tournament_id}`")
            else:
                lines.append(f"{i}. **{tournament_name}**")
                lines.append(f"   📅 {tournament_date}")
                lines.append(f"   ID: `{tournament_id}`")
                lines.append(f"   💬 `/congratulate {tournament_id}`")
            
            lines.append("")  # Пустая строка между турнирами
        
        lines.append(f"💡 Используйте `/congratulate <id>` для поздравления по конкретному турниру")
        
        result = "\n".join(lines)
        logger.info(f"Сформирован список из {len(tournaments_to_show)} турниров")
        return result
        
    except Exception as e:
        logger.error(f"Ошибка при получении списка турниров: {e}")
        return None