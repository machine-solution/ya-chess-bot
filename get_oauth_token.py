#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Скрипт для обмена кода подтверждения на OAuth токен
Файл: get_oauth_token.py
"""

import requests
import json
import os
from typing import Optional
from dotenv import load_dotenv

# Загружаем переменные из .env файла
load_dotenv()

def exchange_code_for_token(authorization_code: str, client_id: str, client_secret: str) -> Optional[str]:
    """
    Обменивает код подтверждения на OAuth токен
    
    Args:
        authorization_code (str): Код подтверждения
        client_id (str): Client ID приложения
        client_secret (str): Client Secret приложения
        
    Returns:
        Optional[str]: OAuth токен или None при ошибке
    """
    
    url = "https://oauth.yandex.ru/token"
    
    data = {
        'grant_type': 'authorization_code',
        'code': authorization_code,
        'client_id': client_id,
        'client_secret': client_secret
    }
    
    headers = {
        'Content-Type': 'application/x-www-form-urlencoded'
    }
    
    try:
        print(f"Отправка запроса для обмена кода {authorization_code} на токен...")
        response = requests.post(url, data=data, headers=headers)
        
        print(f"Статус ответа: {response.status_code}")
        
        if response.status_code == 200:
            token_data = response.json()
            access_token = token_data.get('access_token')
            
            if access_token:
                print(f"✅ Токен получен успешно!")
                print(f"Access Token: {access_token}")
                print(f"Тип токена: {token_data.get('token_type', 'Bearer')}")
                print(f"Срок действия: {token_data.get('expires_in', 'неизвестно')} секунд")
                
                # Сохраняем токен в файл
                with open('oauth_token.txt', 'w') as f:
                    f.write(access_token)
                print(f"Токен сохранен в файл oauth_token.txt")
                
                return access_token
            else:
                print("❌ Токен не найден в ответе")
                print(f"Ответ: {token_data}")
        else:
            print(f"❌ Ошибка при получении токена: {response.status_code}")
            print(f"Ответ: {response.text}")
            
    except Exception as e:
        print(f"❌ Ошибка при запросе: {e}")
    
    return None

def main():
    """
    Основная функция
    """
    print("=" * 60)
    print("ОБМЕН КОДА ПОДТВЕРЖДЕНИЯ НА OAUTH ТОКЕН")
    print("=" * 60)
    
    # Код подтверждения
    authorization_code = os.getenv('YANDEX_ACCEPT_CODE')
    
    # Нужно получить Client ID и Client Secret из переменных окружения
    client_id = os.getenv('YANDEX_CLIENT_ID')
    client_secret = os.getenv('YANDEX_CLIENT_SECRET')
    
    if not client_id or not client_secret:
        print("❌ Необходимо установить переменные окружения:")
        print("export YANDEX_CLIENT_ID='ваш_client_id'")
        print("export YANDEX_CLIENT_SECRET='ваш_client_secret'")
        print()
        print("Client ID и Client Secret можно получить в консоли разработчика:")
        print("https://oauth.yandex.ru/")
        return
    
    print(f"Client ID: {client_id}")
    print(f"Client Secret: {client_secret[:8]}...")
    print(f"Код подтверждения: {authorization_code}")
    print()
    
    # Обмениваем код на токен
    token = exchange_code_for_token(authorization_code, client_id, client_secret)
    
    if token:
        print()
        print("🎉 УСПЕШНО! Теперь вы можете использовать токен:")
        print(f"export YANDEX_OAUTH_TOKEN='{token}'")
        print()
        print("Или запустить бота:")
        print("python main.py")
    else:
        print()
        print("❌ Не удалось получить токен. Проверьте:")
        print("1. Правильность Client ID и Client Secret")
        print("2. Актуальность кода подтверждения")
        print("3. Настройки приложения в консоли разработчика")

if __name__ == "__main__":
    main()
