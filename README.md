# Приложение для управления библиотекой книг (MVP)

Учебный проект по дисциплине «Технология разработки программного обеспечения» (УУНиТ, кафедра ВМиК, группа МКН-401Б).

## Стек

- Клиент: Vue 3, TypeScript, Vite, Vitest
- Сервер: Python 3.12, FastAPI, Pydantic, SQLAlchemy 2.0, Argon2, PyJWT, boto3
- База данных: PostgreSQL 16 (`tsvector`, `pg_trgm`, индексы по нормализованным полям)
- Объектное хранилище: Garage (S3 API)
- Контейнеризация: Docker Compose (4 сервиса)
- CI/CD: GitHub Actions (`.github/workflows/ci.yml`)

## Структура репозитория

- `backend/` — модульный монолит FastAPI, SQL-схема (`sql/001_init.sql`), модульные и API-тесты
- `frontend/` — веб-интерфейс Vue 3 + TypeScript, общий компонент `BookCard.vue`, тесты Vitest
- `garage/` — конфигурация локального S3-хранилища Garage
- `.github/workflows/ci.yml` — конвейер CI/CD
- `docs/screenshots/` — папка для скриншотов отчета

## Быстрый старт через Docker Compose

1. Скопируйте файл переменных окружения:
   ```bash
   cp .env.example .env
   ```
2. Запустите PostgreSQL и Garage:
   ```bash
   docker compose up -d postgres garage
   ```
3. Один раз инициализируйте одиночный узел Garage и создайте бакет `library-books`:
   ```bash
   docker compose exec garage /garage status
   # Подставьте полученный Node ID вместо <NODE_ID>
   docker compose exec garage /garage layout assign -z dc1 -c 1G <NODE_ID>
   docker compose exec garage /garage layout apply --version 1
   docker compose exec garage /garage bucket create library-books
   docker compose exec garage /garage key create library-app
   docker compose exec garage /garage bucket allow --read --write --owner library-books --key library-app
   ```
   Впишите выданные `Key ID` и `Secret key` в `.env` (`S3_ACCESS_KEY`, `S3_SECRET_KEY`).
   (Если нужно быстро запустить без инициализации Garage, задайте `STORAGE_BACKEND=local` в `.env`.)
4. Соберите и запустите все сервисы:
   ```bash
   docker compose up -d --build
   ```
5. Заполните демонстрационные данные (пользователи и 4 книги):
   ```bash
   docker compose exec backend python -m app.seed
   ```
   - Веб-интерфейс: `http://localhost:8080`
   - Swagger UI: `http://localhost:8080/docs`
   - Демо-аккаунты: `admin@library.local` / `admin12345` и `reader@library.local` / `reader12345`

## Локальный запуск тестов

Backend:
```bash
cd backend
pip install -r requirements-dev.txt
ruff check app tests
pytest --cov=app --cov-report=term-missing
```

Frontend:
```bash
cd frontend
npm install
npm run typecheck
npm test
npm run build
```

## Генерация TypeScript-типов из OpenAPI

При запущенном сервере FastAPI выполните в каталоге `frontend/`:
```bash
npm run gen:api
```
