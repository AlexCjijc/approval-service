# Approval Service

Сервис согласования контента перед публикацией.

## Описание

Сервис управления заявками на согласование контента. Позволяет создавать заявки, просматривать их, а также согласовывать, отклонять или отменять. Поддерживает изоляцию данных между workspace, идемпотентность запросов и аудит действий.

## Технологии

- Python 3.11
- FastAPI
- SQLAlchemy (async)
- PostgreSQL / SQLite
- Alembic
- Pytest
- Docker & Docker Compose

## Быстрый старт

### Локальный запуск

1. **Клонировать репозиторий:**
```bash
git clone <repository-url>
cd approval-service
```

2. **Создать виртуальное окружение:**
```bash
python -m venv venv
source venv/bin/activate  # Linux/Mac
# или
venv\Scripts\activate  # Windows
```

3. **Установить зависимости:**
```bash
pip install -r requirements.txt
```

4. **Настроить переменные окружения:**
```bash
# Для SQLite (по умолчанию)
export DATABASE_URL="sqlite:///./approval.db"

# Для Windows
set DATABASE_URL="sqlite:///./approval.db"

# Или для PostgreSQL
export DATABASE_URL="postgresql://user:password@localhost:5432/approval"
```

5. **Применить миграции:**
```bash
alembic upgrade head
```

6. **Запустить сервер:**
```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

7. **Открыть документацию:**
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

### Запуск через Docker

```bash
# Собрать и запустить
docker-compose up -d

# Применить миграции
docker-compose exec approval-service alembic upgrade head

# Проверить статус
curl http://localhost:8000/health

# Остановить
docker-compose down
```

## Тестирование

### Запуск всех тестов
```bash
pytest tests/ -v
```

### Запуск с покрытием
```bash
pytest tests/ --cov=app --cov-report=html
```

### Запуск конкретного теста
```bash
pytest tests/test_requests.py::test_create_approval_request -v
```

### Ожидаемый результат
```
======================== 8 passed in 2.64s ========================
```

## API Endpoints

| Метод | Эндпоинт | Описание |
|-------|----------|----------|
| GET | `/health` | Проверка здоровья |
| GET | `/ready` | Проверка готовности |
| POST | `/api/v1/workspaces/{workspace_id}/approval-requests` | Создать заявку |
| GET | `/api/v1/workspaces/{workspace_id}/approval-requests` | Список заявок |
| GET | `/api/v1/workspaces/{workspace_id}/approval-requests/{request_id}` | Получить заявку |
| POST | `/api/v1/workspaces/{workspace_id}/approval-requests/{request_id}/approve` | Согласовать |
| POST | `/api/v1/workspaces/{workspace_id}/approval-requests/{request_id}/reject` | Отклонить |
| POST | `/api/v1/workspaces/{workspace_id}/approval-requests/{request_id}/cancel` | Отменить |

## Примеры запросов

### Создание заявки
```bash
curl -X POST "http://localhost:8000/api/v1/workspaces/ws_123/approval-requests" \
  -H "Content-Type: application/json" \
  -H "X-Workspace-Id: ws_123" \
  -H "X-User-Id: user_1" \
  -d '{
    "source_type": "publication",
    "source_id": "pub_123",
    "title": "Instagram reel draft",
    "description": "Needs final approval",
    "reviewer_user_ids": ["usr_1", "usr_2"]
  }'
```

### Создание заявки с идемпотентностью
```bash
curl -X POST "http://localhost:8000/api/v1/workspaces/ws_123/approval-requests" \
  -H "Content-Type: application/json" \
  -H "X-Workspace-Id: ws_123" \
  -H "X-User-Id: user_1" \
  -d '{
    "source_type": "publication",
    "source_id": "pub_123",
    "title": "Instagram reel draft",
    "description": "Needs final approval",
    "reviewer_user_ids": ["usr_1", "usr_2"],
    "idempotency_key": "unique_key_123"
  }'
```

### Получить список заявок
```bash
curl -X GET "http://localhost:8000/api/v1/workspaces/ws_123/approval-requests?limit=10&offset=0" \
  -H "X-Workspace-Id: ws_123" \
  -H "X-User-Id: user_reader"
```

### Получить список с фильтром по статусу
```bash
curl -X GET "http://localhost:8000/api/v1/workspaces/ws_123/approval-requests?status=pending" \
  -H "X-Workspace-Id: ws_123" \
  -H "X-User-Id: user_reader"
```

### Получить одну заявку
```bash
curl -X GET "http://localhost:8000/api/v1/workspaces/ws_123/approval-requests/{request_id}" \
  -H "X-Workspace-Id: ws_123" \
  -H "X-User-Id: user_reader"
```

### Согласовать
```bash
curl -X POST "http://localhost:8000/api/v1/workspaces/ws_123/approval-requests/{request_id}/approve" \
  -H "Content-Type: application/json" \
  -H "X-Workspace-Id: ws_123" \
  -H "X-User-Id: user_approver" \
  -d '{"comment": "Approved"}'
```

### Отклонить
```bash
curl -X POST "http://localhost:8000/api/v1/workspaces/ws_123/approval-requests/{request_id}/reject" \
  -H "Content-Type: application/json" \
  -H "X-Workspace-Id: ws_123" \
  -H "X-User-Id: user_rejecter" \
  -d '{"reason": "Brand tone is wrong"}'
```

### Отменить
```bash
curl -X POST "http://localhost:8000/api/v1/workspaces/ws_123/approval-requests/{request_id}/cancel" \
  -H "Content-Type: application/json" \
  -H "X-Workspace-Id: ws_123" \
  -H "X-User-Id: user_canceler" \
  -d '{"reason": "Draft was removed"}'
```

### Проверка здоровья
```bash
curl http://localhost:8000/health
# Ответ: {"status":"healthy"}

curl http://localhost:8000/ready
# Ответ: {"status":"ready"}
```

## Аутентификация

Для локального запуска используется auth-заглушка через HTTP headers:

| Header | Описание | Пример |
|--------|----------|--------|
| `X-Workspace-Id` | ID рабочего пространства | `ws_123` |
| `X-User-Id` | ID пользователя | `user_1` |
| `X-Permissions` | Список разрешений через запятую | `approval:read,approval:create` |

### Разрешения

| Разрешение | Описание |
|------------|----------|
| `approval:read` | Чтение заявок |
| `approval:create` | Создание заявок |
| `approval:decide` | Согласование/отклонение |
| `approval:cancel` | Отмена заявок |

### Пример с разрешениями
```bash
curl -X GET "http://localhost:8000/api/v1/workspaces/ws_123/approval-requests" \
  -H "X-Workspace-Id: ws_123" \
  -H "X-User-Id: user_reader" \
  -H "X-Permissions: approval:read"
```

## Структура проекта

```
.
├── app/
│   ├── api/              # API эндпоинты
│   │   └── v1/
│   │       ├── endpoints/
│   │       │   └── requests.py
│   │       └── __init__.py
│   ├── core/             # Конфигурация, БД, логирование
│   │   ├── auth.py
│   │   ├── config.py
│   │   ├── database.py
│   │   ├── events.py
│   │   └── logging.py
│   ├── models/           # SQLAlchemy модели
│   │   └── request.py
│   ├── schemas/          # Pydantic схемы
│   │   └── request.py
│   ├── services/         # Бизнес-логика
│   │   └── request_service.py
│   └── main.py           # Точка входа
├── tests/                # Тесты
│   └── test_requests.py
├── alembic/              # Миграции
│   └── versions/
│       └── 001_initial_migration.py
├── docker-compose.yml    # Docker Compose
├── Dockerfile            # Docker конфигурация
├── requirements.txt      # Зависимости
├── README.md             # Документация
└── DESIGN.md             # Дизайн-документ
```

## Миграции

```bash
# Создать новую миграцию
alembic revision --autogenerate -m "description"

# Применить миграции
alembic upgrade head

# Откатить миграцию
alembic downgrade -1

# Просмотр истории миграций
alembic history
```

## Переменные окружения

| Переменная | Описание | По умолчанию |
|------------|----------|--------------|
| `DATABASE_URL` | URL подключения к БД | `sqlite:///./approval.db` |
| `LOG_LEVEL` | Уровень логирования | `INFO` |
| `LOG_FORMAT` | Формат логов (json/text) | `json` |

## Ошибки и их коды

| Код | Описание |
|-----|----------|
| 200 | Успешный запрос |
| 201 | Создано |
| 400 | Неверный запрос |
| 403 | Доступ запрещен |
| 404 | Заявка не найдена |
| 409 | Конфликт (повторное решение) |
| 422 | Ошибка валидации |
| 500 | Внутренняя ошибка сервера |

