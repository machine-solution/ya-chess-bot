# Получение OAuth токена для Яндекс форм API

## Шаг 1: Получение Client ID и Client Secret

### 1. Перейдите в консоль разработчика Яндекса
https://oauth.yandex.ru/

### 2. Создайте новое приложение
- Нажмите "Создать приложение"
- Выберите тип "Веб-сервис"
- Укажите название: "Ya Chess Bot"
- Добавьте описание: "Бот для управления шахматным клубом"

### 3. Настройте права доступа
- В разделе "Права доступа" добавьте:
  - `forms:read` - чтение форм
  - `forms:write` - запись в формы (если нужно)

### 4. Получите Client ID и Client Secret
- Скопируйте **Client ID** и **Client Secret**
- Установите их как переменные окружения:

```bash
export YANDEX_CLIENT_ID="ваш_client_id"
export YANDEX_CLIENT_SECRET="ваш_client_secret"
```

## Шаг 2: Получение кода подтверждения

### 1. Сформируйте URL для авторизации
```
https://oauth.yandex.ru/authorize?response_type=code&client_id=ВАШ_CLIENT_ID&redirect_uri=https://oauth.yandex.ru/verification_code
```

### 2. Откройте URL в браузере
- Войдите в аккаунт Яндекса
- Подтвердите доступ для приложения
- Скопируйте код подтверждения из адресной строки

## Шаг 3: Обмен кода на токен

### У вас уже есть код подтверждения: `6pgq6mxmrvaszuqp`

Теперь запустите скрипт для получения токена:

```bash
python get_oauth_token.py
```

## Шаг 4: Использование токена

После получения токена установите его:

```bash
export YANDEX_OAUTH_TOKEN="полученный_токен"
```

И запустите бота:

```bash
python main.py
```

## Альтернативный способ (ручной)

Если скрипт не работает, можете сделать запрос вручную:

```bash
curl -X POST https://oauth.yandex.ru/token \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "grant_type=authorization_code&code=6pgq6mxmrvaszuqp&client_id=ВАШ_CLIENT_ID&client_secret=ВАШ_CLIENT_SECRET"
```

## Проверка токена

После получения токена можете проверить его:

```bash
curl -H "Authorization: OAuth ВАШ_ТОКЕН" \
  "https://forms.yandex.ru/api/v1/forms/686b8df502848f9278036ce3/responses"
```