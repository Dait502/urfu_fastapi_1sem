# FastAPI-микросервисы: ToDo и Short URL

Итоговый проект по дисциплине «Разработка информационных систем».

Два независимых микросервиса на **FastAPI** с хранением данных в **SQLite**, упакованные в Docker-контейнеры с именованными томами.

| Сервис | Директория | Порт | Docker Hub |
|---|---|---|---|
| ToDo-сервис | [`todo_app/`](todo_app) | 8000 | [`simplyigor/todo-service:latest`](https://hub.docker.com/r/simplyigor/todo-service) |
| Сокращение ссылок | [`shorturl_app/`](shorturl_app) | 8001 | [`simplyigor/shorturl-service:latest`](https://hub.docker.com/r/simplyigor/shorturl-service) |

Автоматическая документация (Swagger UI) доступна по адресу `/docs` у каждого сервиса:
- http://localhost:8000/docs — ToDo
- http://localhost:8001/docs — Short URL

## Структура репозитория

```
.
├── todo_app/
│   ├── main.py            # FastAPI-приложение ToDo
│   ├── requirements.txt
│   └── Dockerfile
├── shorturl_app/
│   ├── main.py            # FastAPI-приложение Short URL
│   ├── requirements.txt
│   └── Dockerfile
├── docker-compose.yml     # запуск обоих сервисов одной командой (опционально)
└── README.md
```

## API

### ToDo-сервис

| Метод | Путь | Описание |
|---|---|---|
| `POST` | `/items` | Создать задачу: `{"title": "...", "description": "...", "completed": false}` (`description` и `completed` необязательны) |
| `GET` | `/items` | Список всех задач |
| `GET` | `/items/{item_id}` | Задача по ID |
| `PUT` | `/items/{item_id}` | Обновить задачу (можно передать только изменяемые поля) |
| `DELETE` | `/items/{item_id}` | Удалить задачу |

Таблица `items` создаётся автоматически при запуске. База: `/app/data/todo.db`.

### Сервис сокращения URL

| Метод | Путь | Описание |
|---|---|---|
| `POST` | `/shorten` | Принимает `{"url": "https://..."}`, возвращает `short_id` и короткую ссылку |
| `GET` | `/{short_id}` | Редирект (307) на полный URL |
| `GET` | `/stats/{short_id}` | JSON с информацией о ссылке: полный URL, дата создания, число переходов |

Таблица `urls` (`short_id -> full_url`) создаётся автоматически при запуске. База: `/app/data/shorturl.db`.

## Локальный запуск (без Docker)

Требуется Python 3.10+.

```bash
cd todo_app
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

```bash
cd shorturl_app
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload --port 8001
```

При локальном запуске база создаётся в `./data/` рядом с `main.py` (путь можно поменять переменной окружения `DATA_DIR`).

## Запуск через Docker

### 1. Сборка образов

```bash
docker build -t simplyigor/todo-service:latest todo_app/
docker build -t simplyigor/shorturl-service:latest shorturl_app/
```

### 2. Создание именованных томов

```bash
docker volume create todo_data
docker volume create shorturl_data
```

### 3. Запуск контейнеров

```bash
docker run -d --name todo -p 8000:80 -v todo_data:/app/data simplyigor/todo-service:latest
docker run -d --name shorturl -p 8001:80 -v shorturl_data:/app/data simplyigor/shorturl-service:latest
```

### Запуск готовых образов с Docker Hub

Образы собраны под `linux/amd64` и `linux/arm64`.

```bash
docker run -d -p 8000:80 -v todo_data:/app/data simplyigor/todo-service:latest
docker run -d -p 8001:80 -v shorturl_data:/app/data simplyigor/shorturl-service:latest
```

### Альтернатива: docker compose

```bash
docker compose up -d --build
```

## Проверка работоспособности (curl)

### ToDo

```bash
# создать задачу
curl -X POST http://localhost:8000/items \
  -H "Content-Type: application/json" \
  -d '{"title": "Сдать итоговый проект", "description": "РИС, 1 семестр"}'

# список задач
curl http://localhost:8000/items

# получить, обновить, удалить
curl http://localhost:8000/items/1
curl -X PUT http://localhost:8000/items/1 -H "Content-Type: application/json" -d '{"completed": true}'
curl -X DELETE http://localhost:8000/items/1
```

### Short URL

```bash
# создать короткую ссылку
curl -X POST http://localhost:8001/shorten \
  -H "Content-Type: application/json" \
  -d '{"url": "https://fastapi.tiangolo.com/tutorial/"}'
# -> {"short_id":"aB3xYz","short_url":"http://localhost:8001/aB3xYz","full_url":"https://fastapi.tiangolo.com/tutorial/"}

# редирект
curl -i http://localhost:8001/aB3xYz

# статистика
curl http://localhost:8001/stats/aB3xYz
```

### Сохранение данных после перезапуска

```bash
docker restart todo shorturl
curl http://localhost:8000/items          # задачи на месте
curl http://localhost:8001/stats/aB3xYz   # ссылка на месте
```

Данные сохраняются, потому что файлы SQLite лежат в `/app/data`, а эта директория подключена как именованный том (`todo_data`, `shorturl_data`). Даже если удалить контейнер (`docker rm -f todo`) и запустить новый с тем же томом, данные останутся.
