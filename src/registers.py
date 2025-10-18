#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Модуль для работы с регистрациями участников шахматного клуба
Файл: src/registers.py
"""

import os
import pandas as pd
import json
import re
import requests
from typing import Dict, Optional, List
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

# Константы
DATA_DIR = "data"
REGISTERS_DIR = os.path.join(DATA_DIR, "registers")
USERS_DIR = os.path.join(DATA_DIR, "users")
FORM_ID = "686b8df502848f9278036ce3"  # ID формы Яндекс форм

def clean_staff_login(login: str) -> str:
    """
    Очищает и нормализует логин staff
    
    Args:
        login (str): Исходный логин
        
    Returns:
        str: Очищенный логин
    """
    if not login or pd.isna(login):
        return ""
    
    login = str(login).strip()
    
    # Убираем ссылки на staff.yandex-team.ru
    if "staff.yandex-team.ru" in login:
        match = re.search(r'staff\.yandex-team\.ru/([^/\s]+)', login)
        if match:
            login = match.group(1)
        else:
            return ""
    
    # Убираем email адреса (оставляем только часть до @)
    if "@" in login and "." in login and login.count("@") == 1:
        if re.match(r'^[^@]+@[^@]+\.[^@]+$', login):
            login = login.split("@")[0]
    
    # Убираем лишние @ в начале и конце
    login = login.strip("@")
    
    # Убираем пробелы и лишние символы
    login = re.sub(r'[^\w\-\.]', '', login)
    
    return login

def normalize_lichess_login(login: str) -> str:
    """
    Нормализует логин Lichess
    
    Args:
        login (str): Исходный логин
        
    Returns:
        str: Нормализованный логин
    """
    if not login or pd.isna(login):
        return ""
    
    login = str(login).strip()
    
    # Убираем лишние пробелы и символы
    login = re.sub(r'[^\w\-\.]', '', login)
    
    return login

def create_user_mappings() -> bool:
    """
    Создает маппинги пользователей из файлов регистраций
    
    Returns:
        bool: True если маппинги созданы успешно
    """
    logger.info("Создание маппингов пользователей...")
    
    # Создаем директорию если не существует
    os.makedirs(USERS_DIR, exist_ok=True)
    
    # Пути к файлам
    registers_file = os.path.join(REGISTERS_DIR, "registers.csv")
    exceptions_file = os.path.join(REGISTERS_DIR, "exceptions.csv")
    
    try:
        # Загружаем основные данные регистраций
        logger.info(f"Загружаю данные из {registers_file}...")
        df = pd.read_csv(registers_file)
        logger.info(f"Загружено {len(df)} записей")
        
        # Загружаем исключения если есть
        exceptions_df = None
        if os.path.exists(exceptions_file):
            logger.info(f"Загружаю исключения из {exceptions_file}...")
            exceptions_df = pd.read_csv(exceptions_file)
            logger.info(f"Загружено {len(exceptions_df)} исключений")
        
        # Применяем исключения
        if exceptions_df is not None and len(exceptions_df) > 0:
            df = apply_exceptions(df, exceptions_df)
        
        # Очищаем данные
        df_clean = clean_data(df)
        
        # Создаем маппинги
        lichess_to_staff, staff_to_lichess = create_mappings(df_clean)
        
        # Сохраняем маппинги
        save_mappings(lichess_to_staff, staff_to_lichess)
        
        logger.info("Маппинги созданы успешно!")
        return True
        
    except Exception as e:
        logger.error(f"Ошибка при создании маппингов: {e}")
        return False

def apply_exceptions(df: pd.DataFrame, exceptions_df: pd.DataFrame) -> pd.DataFrame:
    """
    Применяет исключения к данным
    
    Args:
        df (pd.DataFrame): Основные данные
        exceptions_df (pd.DataFrame): Исключения
        
    Returns:
        pd.DataFrame: Обновленные данные
    """
    logger.info("Применение исключений...")
    
    df_updated = df.copy()
    updated_count = 0
    new_count = 0
    
    for _, exception_row in exceptions_df.iterrows():
        lichess_login = exception_row['lichess_login']
        staff_login = exception_row['staff_login']
        
        # Ищем существующие записи
        staff_mask = df_updated['Логин на staff'].str.contains(staff_login, na=False, regex=False)
        lichess_mask = df_updated['Логин на lichess'].str.contains(lichess_login, na=False, regex=False)
        update_mask = staff_mask | lichess_mask
        
        if update_mask.any():
            # Обновляем существующие записи
            df_updated.loc[update_mask, 'Логин на lichess'] = lichess_login
            df_updated.loc[update_mask, 'Логин на staff'] = staff_login
            df_updated.loc[update_mask, 'Имя фамилия'] = exception_row['ФИО']
            updated_count += update_mask.sum()
            logger.info(f"Обновлено {update_mask.sum()} записей для {lichess_login} -> {staff_login}")
        else:
            # Добавляем новую запись
            new_record = {
                'ID': f"EXCEPTION_{new_count + 1}",
                'Время создания': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'Имя фамилия': exception_row['ФИО'],
                'Логин на lichess': lichess_login,
                'Логин на staff': staff_login
            }
            df_updated = pd.concat([df_updated, pd.DataFrame([new_record])], ignore_index=True)
            new_count += 1
            logger.info(f"Добавлена новая запись для {lichess_login} -> {staff_login}")
    
    logger.info(f"Применено исключений: {updated_count} обновлений, {new_count} новых записей")
    return df_updated

def clean_data(df: pd.DataFrame) -> pd.DataFrame:
    """
    Очищает данные регистраций
    
    Args:
        df (pd.DataFrame): Исходные данные
        
    Returns:
        pd.DataFrame: Очищенные данные
    """
    logger.info("Очистка данных...")
    
    df_clean = df.copy()
    initial_count = len(df_clean)
    
    # Очищаем логины staff
    df_clean['Логин на staff_cleaned'] = df_clean['Логин на staff'].apply(clean_staff_login)
    
    # Очищаем логины Lichess
    df_clean['Логин на lichess_cleaned'] = df_clean['Логин на lichess'].apply(normalize_lichess_login)
    
    # Убираем строки с пустыми очищенными логинами
    df_clean = df_clean[
        (df_clean['Логин на lichess_cleaned'] != '') & 
        (df_clean['Логин на staff_cleaned'] != '') &
        (df_clean['Имя фамилия'].notna())
    ]
    
    logger.info(f"Убрано строк с пустыми ключевыми полями: {initial_count - len(df_clean)}")
    
    # Убираем дубликаты по очищенным логинам
    df_clean = df_clean.drop_duplicates(subset=['Логин на lichess_cleaned', 'Логин на staff_cleaned'])
    
    # Очищаем пробелы в строковых полях
    string_columns = ['Имя фамилия']
    for col in string_columns:
        if col in df_clean.columns:
            df_clean[col] = df_clean[col].astype(str).str.strip()
    
    logger.info(f"Итоговый размер данных: {len(df_clean)} строк")
    return df_clean

def create_mappings(df: pd.DataFrame) -> tuple[Dict, Dict]:
    """
    Создает маппинги логинов
    
    Args:
        df (pd.DataFrame): Обработанные данные
        
    Returns:
        tuple[Dict, Dict]: (lichess_to_staff, staff_to_lichess)
    """
    logger.info("Создание маппингов логинов...")
    
    lichess_to_staff = {}
    staff_to_lichess = {}
    
    # Сортируем по дате создания
    df_sorted = df.sort_values('created')
    
    for _, row in df_sorted.iterrows():
        lichess_login = row['Логин на lichess_cleaned']
        staff_login = row['Логин на staff_cleaned']
        full_name = str(row['Имя фамилия']).strip()
        
        # Пропускаем пустые логины
        if not lichess_login or not staff_login:
            continue
        
        # Создаем маппинги
        lichess_to_staff[lichess_login] = {
            'staff_login': staff_login,
            'full_name': full_name
        }
        
        staff_to_lichess[staff_login] = {
            'lichess_login': lichess_login,
            'full_name': full_name
        }
    
    logger.info(f"Создан маппинг Lichess -> Staff: {len(lichess_to_staff)} записей")
    logger.info(f"Создан маппинг Staff -> Lichess: {len(staff_to_lichess)} записей")
    
    return lichess_to_staff, staff_to_lichess

def save_mappings(lichess_to_staff: Dict, staff_to_lichess: Dict) -> bool:
    """
    Сохраняет маппинги в JSON файлы
    
    Args:
        lichess_to_staff (Dict): Маппинг Lichess -> Staff
        staff_to_lichess (Dict): Маппинг Staff -> Lichess
        
    Returns:
        bool: True если сохранение успешно
    """
    try:
        # Сохраняем маппинг Lichess -> Staff
        lichess_file = os.path.join(USERS_DIR, "lichess_to_staff_mapping.json")
        with open(lichess_file, 'w', encoding='utf-8') as f:
            json.dump(lichess_to_staff, f, ensure_ascii=False, indent=2)
        logger.info(f"Маппинг Lichess -> Staff сохранен в {lichess_file}")
        
        # Сохраняем маппинг Staff -> Lichess
        staff_file = os.path.join(USERS_DIR, "staff_to_lichess_mapping.json")
        with open(staff_file, 'w', encoding='utf-8') as f:
            json.dump(staff_to_lichess, f, ensure_ascii=False, indent=2)
        logger.info(f"Маппинг Staff -> Lichess сохранен в {staff_file}")
        
        return True
        
    except Exception as e:
        logger.error(f"Ошибка при сохранении маппингов: {e}")
        return False

def download_registers_csv_official_api() -> bool:
    """
    Скачивает CSV файл с регистрациями через официальное API Яндекс форм
    
    Returns:
        bool: True если файл скачан успешно
    """
    logger.info("Скачивание CSV файла через официальное API Яндекс форм...")
    
    # Получаем токен из переменной окружения
    oauth_token = os.getenv('YANDEX_OAUTH_TOKEN')
    
    if not oauth_token:
        logger.error("Необходим OAuth токен для работы с API")
        logger.info("Установите переменную окружения YANDEX_OAUTH_TOKEN")
        logger.info("Получить токен можно здесь: https://yandex.ru/dev/id/doc/ru/")
        return False
    
    # Создаем директорию если не существует
    os.makedirs(REGISTERS_DIR, exist_ok=True)
    
    # URL для получения ответов формы через официальное API
    url = f"https://api.forms.yandex.net/v1/surveys/{FORM_ID}/answers"
    
    headers = {
        'Authorization': f'OAuth {oauth_token}',
        'Content-Type': 'application/json',
        'User-Agent': 'YaChessBot/1.0'
    }
    
    # Параметры запроса (не нужны для первой страницы)
    params = {}
    
    try:
        all_answers = []
        columns_info = None
        next_url = None
        page = 1
        
        while True:
            logger.info(f"Загрузка страницы {page}...")
            
            # Используем next_url если есть, иначе обычный URL
            current_url = next_url if next_url else url
            current_params = {} if next_url else params
            
            
            response = requests.get(current_url, headers=headers, params=current_params, timeout=30)
            
            if response.status_code == 401:
                logger.error("Ошибка авторизации. Проверьте OAuth токен")
                return False
            elif response.status_code == 403:
                logger.error("Доступ запрещен. Проверьте права доступа к форме")
                return False
            elif response.status_code == 404:
                logger.error("Форма не найдена. Проверьте ID формы")
                return False
            
            response.raise_for_status()
            
            # Получаем JSON данные
            data = response.json()
            
            # Сохраняем информацию о колонках только с первой страницы
            if columns_info is None and 'columns' in data:
                columns_info = data.get('columns', [])
            
            # Проверяем наличие данных
            if 'answers' not in data or not data['answers']:
                logger.warning(f"Нет данных на странице {page}")
                break
            
            page_answers = data['answers']
            all_answers.extend(page_answers)
            logger.info(f"Страница {page}: получено {len(page_answers)} ответов")
            
            # Проверяем есть ли следующая страница
            next_info = data.get('next', {})
            next_url = next_info.get('next_url')
            
            if not next_url:
                logger.info("Достигнута последняя страница")
                break
            
            # Если next_url относительный, добавляем базовый домен
            if next_url.startswith('/'):
                next_url = f"https://api.forms.yandex.net{next_url}"
            
            # Исправляем версию API с v3 на v1
            next_url = next_url.replace('/v3/', '/v1/')
            
            page += 1
            
            # Защита от бесконечного цикла
            if page > 100:
                logger.warning("Достигнут лимит страниц (100), прерываем загрузку")
                break
        
        logger.info(f"Всего загружено {len(all_answers)} ответов с {page} страниц")
        
        if not all_answers:
            logger.warning("Нет данных для сохранения")
            return False
        
        # Извлекаем названия колонок
        if columns_info:
            column_names = [col.get('text', f'column_{col.get("id", "unknown")}') for col in columns_info]
        else:
            column_names = ['id', 'created', 'Имя фамилия', 'Логин на lichess', 'Логин на staff']  # Fallback
        
        # Создаем DataFrame из всех ответов
        rows = []
        logger.info(f"Обрабатываем {len(all_answers)} ответов...")
        for i, answer in enumerate(all_answers):
            try:
                row = {}
                # Добавляем метаданные
                row['id'] = answer.get('id', '')
                row['created'] = answer.get('created', '')
                
                # Извлекаем данные ответов
                answer_data = answer.get('data', [])
                for j, value_info in enumerate(answer_data):
                    if j < len(column_names):
                        column_name = column_names[j]
                        # Проверяем, что value_info не None
                        if value_info is not None:
                            value = value_info.get('value', '')
                        else:
                            value = ''
                        row[column_name] = value
                
                rows.append(row)
                    
            except Exception as e:
                logger.error(f"Ошибка при обработке ответа {i}: {e}")
                logger.error(f"Ответ: {answer}")
                continue
        
        df = pd.DataFrame(rows)
        
        # Сохраняем в CSV
        output_file = os.path.join(REGISTERS_DIR, "registers.csv")
        df.to_csv(output_file, index=False, encoding='utf-8')
        
        logger.info(f"CSV файл сохранен в {output_file}")
        logger.info(f"Размер файла: {len(df)} строк, {len(df.columns)} колонок")
        logger.info(f"Колонки: {list(df.columns)}")
        
        return True
        
    except requests.RequestException as e:
        logger.error(f"Ошибка при запросе к API: {e}")
        return False
    except Exception as e:
        logger.error(f"Неожиданная ошибка: {e}")
        return False



def refresh_mappings() -> bool:
    """
    Обновляет маппинги пользователей: скачивает свежие регистрации и создает маппинги
    
    Returns:
        bool: True если обновление прошло успешно
    """
    logger.info("=" * 60)
    logger.info("ОБНОВЛЕНИЕ МАППИНГОВ ПОЛЬЗОВАТЕЛЕЙ")
    logger.info("=" * 60)
    
    try:
        # Проверяем наличие OAuth токена
        oauth_token = os.getenv('YANDEX_OAUTH_TOKEN')
        
        if oauth_token:
            logger.info("Найден OAuth токен, используем официальное API")
            download_success = download_registers_csv_official_api()
        else:
            logger.info("OAuth токен не найден, используем старый метод")
            logger.info("Для использования официального API получите токен: https://yandex.ru/dev/id/doc/ru/")
            return False
        
        if not download_success:
            logger.error("Ошибка при скачивании CSV файла")
            return False
        
        logger.info("CSV файл скачан успешно!")
        
        # Создаем маппинги пользователей
        logger.info("Создание маппингов пользователей...")
        mapping_success = create_user_mappings()
        
        if mapping_success:
            logger.info("🎉 Маппинги обновлены успешно!")
            logger.info("=" * 60)
            return True
        else:
            logger.error("Ошибка при создании маппингов")
            return False
            
    except Exception as e:
        logger.error(f"Критическая ошибка при обновлении маппингов: {e}")
        return False

def load_ban_list() -> List[str]:
    """
    Загружает список забаненных пользователей
    
    Returns:
        List[str]: Список забаненных логинов
    """
    ban_list_path = os.path.join(REGISTERS_DIR, 'ban_list.csv')
    ban_list = []
    
    try:
        if os.path.exists(ban_list_path):
            with open(ban_list_path, 'r', encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith('#'):
                        ban_list.append(line.lower())
            logger.info(f"Загружен список банов: {len(ban_list)} пользователей")
        else:
            logger.warning(f"Файл банов не найден: {ban_list_path}")
    except Exception as e:
        logger.error(f"Ошибка при загрузке списка банов: {e}")
    
    return ban_list

def load_lichess_to_staff_mapping() -> Dict[str, Dict]:
    """
    Загружает маппинг Lichess логинов на данные сотрудников
    
    Returns:
        Dict[str, Dict]: Маппинг логинов на данные сотрудников
    """
    mapping_path = os.path.join(USERS_DIR, 'lichess_to_staff_mapping.json')
    mapping = {}
    
    try:
        if os.path.exists(mapping_path):
            with open(mapping_path, 'r', encoding='utf-8') as f:
                mapping = json.load(f)
            logger.info(f"Загружен маппинг пользователей: {len(mapping)} записей")
        else:
            logger.warning(f"Файл маппинга не найден: {mapping_path}")
    except Exception as e:
        logger.error(f"Ошибка при загрузке маппинга пользователей: {e}")
    
    return mapping