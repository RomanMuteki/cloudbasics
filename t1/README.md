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

При необходимости настройки задаются в `.env` (пример — `.env.example`). Если учетные данные меняются после первого запуска, для применения новых потребуется новый том: PostgreSQL инициализирует пользователя только на пустом каталоге данных.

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
