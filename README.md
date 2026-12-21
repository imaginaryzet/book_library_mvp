# Электронная библиотека книг · 0.1.2

Учебное приложение по ТРПО, УУНиТ, кафедра ВМиК, группа МКН-401Б. Сервер работает на Python 3.12 и FastAPI, клиент на Vue 3 и TypeScript. PostgreSQL 16 хранит карточки и историю. Файлы сохраняются в томе Docker или в Garage по протоколу S3.

## Первый запуск на компьютере

Установите Docker Desktop с Compose v2 либо Docker Engine с плагином Compose. Запустите Docker. Распакуйте архив, откройте терминал в папке с `docker-compose.yml` и выполните команды по очереди. При первой сборке нужен интернет.

```sh
docker compose up -d --build --wait
docker compose exec backend python -m app.seed
```

Откройте [каталог](http://localhost:8080), [документацию API](http://localhost:8080/docs) или [проверку сервера](http://localhost:8080/api/health). В режиме по умолчанию health возвращает `storage_backend=local`. Garage запускается вместе с остальными сервисами, но ключи для локального режима не требуются. Копировать .env.example нужно только для изменения настроек.

| Роль | Адрес | Пароль |
|---|---|---|
| Читатель | reader@library.local | reader12345 |
| Администратор | admin@library.local | admin12345 |

Без входа доступны поиск и скачивание. Скрипт seed создаёт две демоучётные записи и, если каталог пуст, четыре небольших EPUB с тестовыми метаданными, без текстов романов. Для чтения загрузите свой EPUB, FB2 или PDF размером до 50 МБ.

Для остановки используйте `docker compose stop`, для повторного запуска — `docker compose start`. Том pg_data хранит записи PostgreSQL, local_books — файлы локального режима. Сохраните оба тома. Перед обновлением сделайте резервную копию базы и файлов. Если в предыдущем выпуске использовали local, до пересоздания контейнера перенесите содержимое /app/data/objects в новый том. Если использовали Garage, сохраните прежний .env с ключами и STORAGE_BACKEND=s3. Изменение режима само по себе файлы не переносит.

## Демонстрация на защите

1. Без входа найдите книгу по номеру `978-5-17-090123-4`. Скачайте найденную «Дюну».
2. Войдите как читатель и выберите скачанный файл в окне загрузки. Убедитесь, что появилось предупреждение о совпадении. Отмените загрузку или выберите существующую книгу.
3. Загрузите отдельный тестовый файл. На вкладке «Моя полка» измените год издания этой книги, например с 2020 на 2021.
4. Войдите как администратор. Откройте «История» на карточке тестовой книги. После проверки удалите только эту тестовую книгу из каталога.
5. Вернитесь в учётную запись читателя. На полке останется карточка с меткой «Удалена». Скачивание заблокировано, карточку можно убрать с полки.

## Настройки и диагностика

- Для другого порта скопируйте `.env.example` в `.env` и добавьте, например, `WEB_PORT=8090` или `API_PORT=8010`. Повторите `docker compose up -d`. Порты Garage 3900 и 3903 также должны быть свободны.
- Если после старта страница не открылась, проверьте `docker compose ps` и `docker compose logs --tail=50 backend postgres frontend`. После загрузки сервера обновите страницу.
- Если PostgreSQL сообщает об отсутствии таблицы users после ошибки прав доступа при самой первой инициализации, убедитесь, что файл backend/sql/001_init.sql доступен для чтения. Для стандартного имени БД и пользователя выполните `docker compose exec postgres psql -v ON_ERROR_STOP=1 -U library -d library -f /docker-entrypoint-initdb.d/001_init.sql`, затем запустите seed.
- Настройки поставки подходят для демонстрации на localhost. Перед сетевой эксплуатацией замените демопароли, JWT_SECRET, пароль базы и ключи Garage, настройте HTTPS. Не публикуйте .env.

## Отдельная установка с Garage

Для чистого каталога скопируйте .env.example в .env, задайте STORAGE_BACKEND=s3. Инициализируйте новый одноузловой кластер один раз. В команде layout assign замените NODE_ID на ID из вывода status.

```sh
docker compose up -d postgres garage
docker compose exec garage /garage status
docker compose exec garage /garage layout assign -z dc1 -c 1G NODE_ID
docker compose exec garage /garage layout apply --version 1
docker compose exec garage /garage bucket create library-books
docker compose exec garage /garage key create library-app
docker compose exec garage /garage bucket allow --read --write --owner library-books --key library-app
```

Впишите Key ID и Secret key в S3_ACCESS_KEY и S3_SECRET_KEY файла .env. Выполните обе команды первого запуска. В панели администратора можно повторно запустить очистку файлов, если Garage был недоступен при удалении.

## Проверки и версии

В каталоге backend в отдельном виртуальном окружении Python 3.12 выполните

```sh
python -m pip install -r requirements-dev.txt
ruff check app tests
pytest --cov=app --cov-report=term-missing --cov-fail-under=60
```

В каталоге frontend с Node.js 22 или 24 выполните

```sh
npm ci
npm run typecheck
npm test
npm run build
```

Для обновления схемы при работающем сервере на порту 8000 выполните в frontend команду `npm run gen:api`. Генератор записывает generated.d.ts, а schema.d.ts сохраняет имена импортируемых типов.

- [Изменения версий](CHANGELOG.md) и [журнал ошибок](docs/BUGS.md)
- [Результаты проверок](docs/checks/) и [снимки интерфейса](docs/screenshots/)
- [Конвейер GitHub Actions](.github/workflows/ci.yml). Развёртывание отключено до настройки переменных и секретов репозитория.

В комплекте с проектом находятся отчёты и локальная история Git. Чтобы изучить коммиты и теги, распакуйте комплект и выполните из папки с файлом library.bundle

```sh
git clone library.bundle library-history
cd library-history
git tag --list
git log --oneline --decorate
git diff --stat v0.1.0 v0.1.2
```

Для проверки старого кода в отдельной папке выполните `git worktree add ../library-original v0.1.0`. Тег восстанавливает код. Восстановление содержимого библиотеки требует резервной копии данных.
