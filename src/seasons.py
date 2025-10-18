#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Модуль для работы с сезонами: список сезонов и выдача кратких результатов.
Сезоны хранятся в ya_chess_bot/data/seasons/<season_id>/
"""

import os
import logging
import csv
from typing import List, Dict, Optional
from datetime import datetime
import pandas as pd

from src.tournaments import get_tournaments_list_sorted, get_tournament_participants_filtered
from src.registers import load_lichess_to_staff_mapping
from src.achievements import count_games_played

logger = logging.getLogger(__name__)

# Базовая директория (относительно корня проекта ya_chess_bot)
BOT_DATA_DIR = os.path.join("data", "seasons")

# Очки за места (как в chess)
TOURNAMENT_POINTS: Dict[int, int] = {
    1: 30, 2: 26, 3: 23, 4: 20, 5: 18, 6: 16, 7: 14, 8: 12, 9: 10, 10: 8,
    11: 7, 12: 6, 13: 5, 14: 4, 15: 3, 16: 2, 17: 2, 18: 1, 19: 1, 20: 1,
}

# Конфигурация сезонов (как в chess/seasons/season_ratings.py)
def load_season_config(season_id: str) -> Optional[Dict]:
    """
    Загружает конфигурацию конкретного сезона из
    ya_chess_bot/data/seasons/results/<season_id>/config.json
    """
    try:
        import json
        season_dir = os.path.join(BOT_DATA_DIR, season_id)
        cfg_path = os.path.join(season_dir, 'config.json')
        if os.path.isfile(cfg_path):
            with open(cfg_path, 'r', encoding='utf-8') as f:
                cfg = json.load(f)
            if isinstance(cfg, dict) and cfg:
                logger.info(f"Загружен конфиг сезона {season_id} из {cfg_path}")
                return cfg
        logger.error(f"Конфиг сезона не найден: {cfg_path}")
        return None
    except Exception as e:
        logger.error(f"Ошибка чтения конфига сезона {season_id}: {e}")
        return None


def _get_results_root() -> str:
    """
    Возвращает директорию сезонов внутри data и гарантирует её наличие.
    """
    os.makedirs(BOT_DATA_DIR, exist_ok=True)
    return BOT_DATA_DIR


def get_seasons_list(limit: int = 10) -> List[Dict[str, str]]:
    """
    Возвращает список последних сезонов (новые сверху).
    Элемент: {id, name, path} где id == имя папки.
    """
    root = _get_results_root()
    if not os.path.isdir(root):
        logger.warning(f"Директория с сезонами не найдена: {root}")
        return []

    try:
        entries = [d for d in os.listdir(root) if os.path.isdir(os.path.join(root, d))]
        # Сортируем по имени убыв., так как имя начинается с даты YYYY-MM-DD
        entries.sort(reverse=True)
        seasons: List[Dict[str, str]] = []
        for dirname in entries:
            season_dir = os.path.join(root, dirname)
            cfg_path = os.path.join(season_dir, 'config.json')
            # Добавляем сезон в список, только если есть конфиг (результаты не требуются)
            if os.path.isfile(cfg_path):
                seasons.append({
                    'id': dirname,
                    'name': dirname,  # имя папки содержит дату и название
                    'path': season_dir
                })
            # Ограничение по количеству уже после фильтрации
            if len(seasons) >= limit:
                break
        logger.info(f"Найдено сезонов: {len(seasons)} (корень: {root})")
        return seasons
    except Exception as e:
        logger.error(f"Ошибка при чтении списка сезонов: {e}")
        return []


def _parse_date(date_str: str) -> Optional[datetime.date]:
    try:
        if 'T' in date_str:
            return datetime.fromisoformat(date_str.replace('Z', '+00:00')).date()
        return datetime.strptime(date_str, '%Y-%m-%d').date()
    except Exception:
        return None


def _is_in_season(t_date: str, season_cfg: Dict) -> bool:
    d = _parse_date(t_date)
    s = _parse_date(season_cfg.get('start_date', ''))
    e = _parse_date(season_cfg.get('end_date', ''))
    if not d or not s or not e:
        return False
    return s <= d <= e


def _is_bounty(t_date: str, season_cfg: Dict) -> bool:
    bounty_start = season_cfg.get('bounty_start_date')
    if not bounty_start:
        return False
    d = _parse_date(t_date)
    b = _parse_date(bounty_start)
    return bool(d and b and d >= b)


def calculate_season_ratings(season_id: str) -> Optional[List[Dict]]:
    """
    Считает рейтинги сезона из турниров и участников (open+swiss, завершенные).
    """
    season_cfg = load_season_config(season_id)
    if not season_cfg:
        return None

    try:
        tournaments = get_tournaments_list_sorted()
        if not tournaments:
            return None

        # Фильтруем турниры сезона
        season_tournaments = [
            t for t in tournaments
            if t.get('status') == 'finished'
            and t.get('tournament_type') == 'swiss'
            and t.get('is_open')
            and _is_in_season(t.get('date', ''), season_cfg)
        ]

        players: Dict[str, Dict] = {}
        # Загружаем маппинг для стабильного получения ФИО и staff логина
        lichess_to_staff = load_lichess_to_staff_mapping()

        for t in season_tournaments:
            tid = t['id']
            t_date = t.get('date', '')
            bounty = _is_bounty(t_date, season_cfg)
            multiplier = season_cfg.get('bounty_multiplier', 1.0) if bounty else 1.0

            # Получаем участников (уже отфильтрованных по бан-листу и обогащенных именами)
            participants = get_tournament_participants_filtered(tid)
            if not participants:
                continue

            # Начисляем очки за места
            for place_idx, p in enumerate(participants, start=1):
                username = p.get('username') or p.get('user', {}).get('name')
                if not username:
                    continue

                if username not in players:
                    mapping_row = lichess_to_staff.get(username, {})
                    players[username] = {
                        'lichess_login': username,
                        'staff_login': p.get('staff_login', '') or mapping_row.get('staff_login', ''),
                        'full_name': p.get('full_name', '') or mapping_row.get('full_name', ''),
                        'season_points': 0.0,
                        'tournaments_played': 0,
                        'best_place': 10**9,
                        'total_game_points': 0.0,
                    }

                # Очки за место
                if place_idx in TOURNAMENT_POINTS:
                    base = TOURNAMENT_POINTS[place_idx]
                    pts = base * multiplier
                    players[username]['season_points'] += pts
                    if place_idx < players[username]['best_place']:
                        players[username]['best_place'] = place_idx

                # Очки за партии
                players[username]['total_game_points'] += float(p.get('points', 0) or 0)

                # Засчитываем участие при достаточном числе партий (минимум половина раундов)
                rounds_count = t.get('rounds_count', 0)
                min_rounds = max(1, (int(rounds_count) + 1) // 2) if rounds_count else 5
                games_played = count_games_played(p)
                if games_played >= min_rounds:
                    players[username]['tournaments_played'] += 1

        # Собираем список и фильтруем нулевые очки
        ratings: List[Dict] = []
        for u, data in players.items():
            if data['season_points'] > 0:
                # Приводим best_place из inf
                if data['best_place'] == 10**9:
                    data['best_place'] = 0
                ratings.append(data)

        # Сортировка как в chess: по season_points desc, tournaments_played desc, best_place asc, total_game_points desc
        ratings.sort(key=lambda r: (
            r['season_points'],
            r['tournaments_played'],
            -r['best_place'] if r['best_place'] else 0,
            r['total_game_points'],
        ), reverse=True)

        return ratings
    except Exception as e:
        logger.error(f"Ошибка при расчете сезона {season_id}: {e}")
        return None


def get_season_short_results_path(season_id: str) -> Optional[str]:
    """
    Возвращает путь к кратким результатам сезона (результат_сезона_краткий.csv), если есть.
    """
    root = _get_results_root()
    season_dir = os.path.join(root, season_id)
    if not os.path.isdir(season_dir):
        logger.warning(f"Сезон не найден: {season_dir}")
        return None

    candidates = [
        "результат_сезона_краткий.csv",
        "result_short.csv",
    ]
    for filename in candidates:
        path = os.path.join(season_dir, filename)
        if os.path.isfile(path):
            return path
    logger.warning(f"Краткие результаты не найдены в сезоне: {season_id}")
    return None


def get_season_full_results_path(season_id: str) -> Optional[str]:
    """
    Возвращает путь к полным результатам сезона (результат_сезона.csv), если есть.
    """
    root = _get_results_root()
    season_dir = os.path.join(root, season_id)
    if not os.path.isdir(season_dir):
        return None
    candidates = [
        "результат_сезона.csv",
        "export.csv",
        "result_full.csv",
    ]
    for filename in candidates:
        path = os.path.join(season_dir, filename)
        if os.path.isfile(path):
            return path
    return None


def calculate_season_results(season_id: str) -> Optional[str]:
    """
    Генерирует файлы результата сезона (полный и краткий), если их нет. Возвращает путь кратких.
    """
    # Всегда пересчитываем результаты, чтобы учесть новые турниры
    ratings = calculate_season_ratings(season_id)
    if not ratings:
        return None

    # Сохраняем как в chess
    root = _get_results_root()
    season_dir = os.path.join(root, season_id)
    os.makedirs(season_dir, exist_ok=True)

    # Полный результат
    full_path = os.path.join(season_dir, "результат_сезона.csv")
    try:
        pd.DataFrame(ratings).to_csv(full_path, index=False, encoding='utf-8')
    except Exception:
        # Fallback без pandas
        keys = [
            'lichess_login', 'staff_login', 'full_name',
            'season_points', 'tournaments_played', 'best_place', 'total_game_points'
        ]
        with open(full_path, 'w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, fieldnames=keys)
            w.writeheader()
            for row in ratings:
                w.writerow({k: row.get(k, '') for k in keys})

    # Краткий результат (как в chess): первые колонки в нужном формате
    short_path = os.path.join(season_dir, "результат_сезона_краткий.csv")
    with open(short_path, 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(["ФИ_lichess_login", "season_points", "tournaments_played", "best_place", "total_game_points"])
        for r in ratings:
            first = f"{r.get('full_name','')}, {r.get('lichess_login','')}" if r.get('full_name') else r.get('lichess_login','')
            w.writerow([
                first,
                f"{float(r.get('season_points', 0)):.1f}",
                r.get('tournaments_played', 0),
                r.get('best_place', 0),
                f"{float(r.get('total_game_points', 0)):.1f}",
            ])

    return short_path


def build_top30_short_no_header(short_csv_path: str) -> Optional[str]:
    """
    Создает файл top-30 кратких результатов без заголовка и возвращает путь.
    Кавычки только на первую колонку (ФИО), как в оригинальном CSV.
    """
    try:
        out_path = short_csv_path.replace("результат_сезона_краткий.csv", "результат_сезона_краткий_top30.csv")
        with open(short_csv_path, 'r', encoding='utf-8') as fin, open(out_path, 'w', encoding='utf-8', newline='') as fout:
            reader = csv.reader(fin)
            # пропускаем заголовок
            header = next(reader, None)
            count = 0
            for row in reader:
                if count >= 30:
                    break
                # Кавычки только на первую колонку (ФИО)
                if len(row) > 0:
                    first_col = f'"{row[0]}"'
                    rest_cols = ','.join(row[1:])
                    fout.write(f"{first_col},{rest_cols}\n")
                count += 1
        return out_path
    except Exception as e:
        logger.error(f"Ошибка при формировании top-30 файла: {e}")
        return None


