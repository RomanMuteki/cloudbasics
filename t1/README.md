# Два контейнера: PostgreSQL и API

Проект запускает два контейнера:

- `db` — PostgreSQL 16, порт наружу не публикуется;
- `api` — Flask + Gunicorn, HTTP API на порту `8000`.

Контейнеры связаны отдельной Docker-сетью `backend`. Данные PostgreSQL хранятся в именованном томе `postgres_data`, поэтому сохраняются после остановки, перезапуска и пересоздания контейнеров. Удаляются только вместе с томом.

## Структура

```text
t1/
├── api/
│   ├── app.py              # HTTP API и параметризованные SQL-запросы
│   ├── Dockerfile
│   └── requirements.txt
├── db/
│   ├── init.sql            # Схема и начальные данные (только для нового тома)
│   └── Dockerfile
├── scripts/
│   └── smoke_test.py       # Интеграционные проверки без внешних библиотек
├── compose.yaml
└── .env.example
```

## Запуск

Нужны запущенный Docker Desktop и Docker Compose v2. Команды выполняются из каталога `t1` в PowerShell или Ubuntu/WSL.

```bash
docker compose up -d --build
docker compose ps
```

Дождитесь состояния `healthy` у обоих контейнеров. API будет доступен по адресу `http://localhost:8000`.

При необходимости настройки задаются в `.env` (пример — `.env.example`). Не используйте учебный пароль по умолчанию в публичном окружении. Если учетные данные меняются после первого запуска, для применения новых потребуется новый том: PostgreSQL инициализирует пользователя только на пустом каталоге данных.

## API

| Метод | Адрес | Назначение |
|---|---|---|
| `GET` | `/health` | Проверка API и соединения с БД |
| `GET` | `/api/products` | Список товаров |
| `GET` | `/api/products?search=mouse&limit=10` | Поиск по части названия |
| `GET` | `/api/products/1` | Товар по ID |
| `POST` | `/api/products` | Добавление товара |

Примеры для Ubuntu/WSL:

```bash
curl "http://localhost:8000/api/products"
curl "http://localhost:8000/api/products?search=mouse&limit=10"
curl -X POST "http://localhost:8000/api/products" \
  -H "Content-Type: application/json" \
  -d '{"name":"Keyboard","price":2490.50}'
```

Для PowerShell вместо `curl` используйте `curl.exe`. Создание товара из PowerShell:

```powershell
$body = @{ name = "Keyboard"; price = 2490.50 } | ConvertTo-Json
Invoke-RestMethod -Uri "http://localhost:8000/api/products" -Method Post -ContentType "application/json" -Body $body
```

## Автоматическое тестирование

Тест проверяет подключение к БД, создание и чтение записи, поиск, валидацию, обработку SQL-инъекций и целостность таблицы. Используется только стандартная библиотека Python.

Из PowerShell с имеющимся виртуальным окружением проекта:

```powershell
..\.venv\Scripts\python.exe scripts\smoke_test.py
```

Из Ubuntu/WSL:

```bash
python3 scripts/smoke_test.py
```

### Проверка сохранности данных

Сразу после первого теста выполните:

```bash
docker compose restart db
```

Затем повторно проверьте созданную запись (скрипт сам дождется готовности БД):

```powershell
..\.venv\Scripts\python.exe scripts\smoke_test.py --check-persistence
```

В Ubuntu/WSL последняя команда: `python3 scripts/smoke_test.py --check-persistence`.

Также можно полностью остановить и снова поднять систему без удаления тома:

```bash
docker compose down
docker compose up -d
```

После этого снова выполните проверку с флагом `--check-persistence`.

## Защита от SQL-инъекций

- Все пользовательские значения передаются в PostgreSQL отдельными параметрами `%s`, а не подставляются в SQL через конкатенацию или f-строки.
- `LIMIT` также передается параметром; `id` преобразуется в целое число маршрутом Flask.
- Название, цена, длина поискового запроса и диапазон `limit` валидируются.
- Ошибки SQL не возвращаются клиенту. Вредоносная строка сохраняется как обычное текстовое значение и не меняет логику запроса.
- Порт PostgreSQL не опубликован на хосте; API работает от непривилегированного пользователя.

## Полезные команды

```bash
# Логи
docker compose logs -f api
docker compose logs -f db

# Состояние контейнеров
docker compose ps

# Остановка с сохранением данных
docker compose down

# Повторная сборка и запуск
docker compose up -d --build

# Полное удаление, включая данные БД (необратимо)
docker compose down -v
```

Скрипт `db/init.sql` автоматически выполняется только при создании нового тома. Он не очищает существующие данные при обычных перезапусках.
