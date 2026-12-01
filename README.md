# Калькулятор трудозатрат

Django-приложение для задач, учета фактических трудозатрат, оценок по
методикам и подготовки спецификаций на разработку.

## Развертывание на Windows

Требуются Python 3.12+, Docker Desktop с запущенным Linux-контейнерным движком
и Docker Compose v2.

1. Создайте локальный файл окружения из корня репозитория:

   ```powershell
   Copy-Item .env.example .env
   ```

2. Откройте `.env` и задайте свои секреты. Сгенерировать `SECRET_KEY` можно
   командой:

   ```powershell
   py -c "import secrets; print(secrets.token_urlsafe(50))"
   ```

   Укажите полученное значение для `SECRET_KEY` и задайте длинный уникальный
   `DB_PASSWORD`. Не добавляйте `.env` в систему контроля версий и не
   используйте примерные значения в production.

3. Создайте виртуальное окружение и установите зависимости:

   ```powershell
   py -m venv venv
   .\venv\Scripts\python.exe -m pip install -r requirements.txt
   ```

4. Запустите PostgreSQL:

   ```powershell
   docker compose up -d db
   docker compose ps
   ```

   Используется официальный облегченный образ `postgres:16-alpine`.
   Данные базы хранятся на хосте в `data/postgres`, а не только внутри
   контейнера. Каталог исключен из Git. Пересоздание контейнера не удаляет
   данные в этом каталоге.

5. Создайте схему приложения и учетную запись администратора:

   ```powershell
   .\venv\Scripts\python.exe .\task_calculator\manage.py migrate
   .\venv\Scripts\python.exe .\task_calculator\manage.py createsuperuser
   ```

6. Запустите приложение:

   ```powershell
   .\venv\Scripts\python.exe .\task_calculator\manage.py runserver
   ```

   Откройте <http://127.0.0.1:8000/>. Django подключается к PostgreSQL по
   адресу `127.0.0.1:5432` с параметрами из `.env`.

Чтобы остановить базу, не удаляя данные:

```powershell
docker compose stop db
```

Для повторного запуска используйте `docker compose start db`. Команда
`docker compose down` также не удаляет bind-volume `data/postgres`; не удаляйте
этот каталог, если требуется сохранить базу. Перед обновлением или переносом
базы сделайте резервную копию.

## Подключение через DBeaver или другую программу

Порт PostgreSQL опубликован только на loopback-интерфейсе хоста и доступен
локальным клиентам. В DBeaver создайте подключение **PostgreSQL** и укажите:

| Поле | Значение |
|---|---|
| Host | `127.0.0.1` |
| Port | значение `DB_PORT` в `.env` (по умолчанию `5432`) |
| Database | значение `DB_NAME` (по умолчанию `taskcalculator`) |
| Username | значение `DB_USER` (по умолчанию `taskcalculator`) |
| Password | значение `DB_PASSWORD` |

Нажмите **Test Connection**, установите предложенный драйвер PostgreSQL,
если DBeaver запросит его, затем сохраните подключение. Для подключения с
другого компьютера не открывайте порт базы в Интернет: используйте защищенную
сеть/VPN и настройте сетевой доступ отдельно.

## Переменные окружения

Настройки PostgreSQL задаются в корневом `.env`:

| Переменная | Назначение | Значение по умолчанию |
|---|---|---|
| `SECRET_KEY` | Секрет Django | обязательный параметр |
| `DB_ENGINE` | Движок БД; `sqlite` используется только для экспорта старой БД | PostgreSQL |
| `DB_NAME` | Имя базы | `taskcalculator` |
| `DB_USER` | Пользователь PostgreSQL | `taskcalculator` |
| `DB_PASSWORD` | Пароль пользователя PostgreSQL | задайте вручную |
| `DB_HOST` | Адрес PostgreSQL для Django | `127.0.0.1` |
| `DB_PORT` | Порт PostgreSQL на хосте | `5432` |

Эти же `DB_NAME`, `DB_USER` и `DB_PASSWORD` используются Compose для
инициализации контейнера. После изменения учетных данных в `.env` уже
инициализированная PostgreSQL-база автоматически не переинициализируется:
измените роль/пароль в PostgreSQL либо создайте чистый каталог данных только
если старые данные можно безвозвратно удалить.

## Перенос данных из SQLite

PostgreSQL — основная база приложения. Существующая `db.sqlite3` автоматически
не импортируется. Чтобы сохранить данные из SQLite, экспортируйте их перед
переключением и импортируйте в уже мигрированную PostgreSQL-базу:

```powershell
New-Item -ItemType Directory -Force data | Out-Null
$env:DB_ENGINE = "sqlite"
.\venv\Scripts\python.exe .\task_calculator\manage.py dumpdata `
  --exclude contenttypes --exclude auth.permission `
  --indent 2 -o data\sqlite-export.json
Remove-Item Env:DB_ENGINE
.\venv\Scripts\python.exe .\task_calculator\manage.py loaddata data\sqlite-export.json
```

Команда временно переключает Django на существующий файл
`task_calculator\db.sqlite3`, после чего переменная удаляется и приложение
снова использует PostgreSQL из `.env`. `loaddata` выполняется после запуска
PostgreSQL и применения миграций. Делайте резервные копии обеих баз и
проверьте результат переноса. Файл экспорта содержит данные приложения и не
должен публиковаться.

## Функциональность

- Создание и назначение задач; редактирование создателем, менеджером или
  назначенным исполнителем.
- Учет времени по этапам, отдельные плановые оценки и выбранная методика.
- Выгрузка сводного отчета по задаче в Excel.
- Создание спецификаций с пунктами требований, перенос пунктов в задачу и
  экспорт технического задания в DOCX.
- Аудит дат и пользователей, создавших или изменивших записи.
