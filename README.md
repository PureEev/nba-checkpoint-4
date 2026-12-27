# NBA Win Probability

Чекпойнт 4 · Никита Бурлака. FastAPI выдаёт вероятность победы с учётом овертайма и сравнивает четыре сохранённые модели регулярного сезона NBA. Обучение не запускается.

## Запуск с PostgreSQL

Из корня ветки PR в Bash с Docker Compose и OpenSSL выполните один раз генерацию локальных секретов. Сохраните файл для повторных запусков с тем же томом базы.

```bash
umask 077
while read -r key; do printf '%s%s\n' "$key" "$(openssl rand -hex 32)"; done < .env.example > .env
docker compose up --build -d
docker compose logs -f api
```

После старта откройте [Swagger UI](http://localhost:18004/docs). Сервис применяет Alembic при старте одного процесса и сохраняет параметры и метрики в таблице `runs`. База доступна только в сети Compose. Для остановки выполните `docker compose down`.

```bash
base=http://localhost:18004
curl -sS "$base/health"
curl -sS "$base/forward" -H 'Content-Type: application/json' \
  -d '{"home_team_id":"1610612760","away_team_id":"1610612745","game_date":"2025-10-21","model_id":"logistic"}'
curl -sS "$base/history?limit=5"
curl -sS "$base/stats"
curl -sS "$base/experiments/logistic/metrics"
curl -sS "$base/models/compare?metric=brier&split=test"
```

В примере вероятность победы хозяев около 0,569. На первом игровом дне `stats_through` равен null. Введите строковые NBA ID из `GET /teams` и дату из окон `GET /health`. Сервис принимает гипотетические пары без проверки расписания. Признаки учитывают только предыдущие дни того же сезона. Год сезона обозначает год окончания. Ошибки входа дают 422, неизвестный эксперимент даёт 404.

## Доступ и история

`GET /info` описывает задачу, `GET /experiments` возвращает конфигурации, `GET /models` включает константный ориентир. Меньшие Brier и log loss лучше. Для сравнения доступны выборки validation (2024/25) и test (2025/26). В основе лежат данные llimllib и ESPN, обучение на 9 519 играх 2016/17–2023/24. Поле `dataset_version` обозначает снимок в поставке по SHA-256 файла модели. Отдельной контрольной суммы исходных таблиц в сборке нет. Загружайте joblib только из доверенного источника.

`POST /forward` и совместимый `POST /predict` сохраняют успешные запросы и ответы в `calls`. История общая и открыта для чтения. `GET /stats` считает вызовы после последней очистки и квантили p50 и p95 в миллисекундах от входа в обработчик до первой отправки записи в БД, без commit, сериализации HTTP и сети.

В Swagger выполните `POST /token` с username `admin` и паролем ADMIN_PASSWORD из .env. Вставьте значение access_token в **Authorize**. JWT действует 30 минут. Только администратор может вызвать `DELETE /history` для полной очистки (204). Отсутствующий или просроченный токен даёт 401, чужая роль даёт 403. Метрики моделей сохраняются.

## Проверка без Docker

Python 3.12, тесты используют временные базы SQLite и готовую модель.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt pytest httpx ruff mypy
ruff check .
mypy
pytest -q
```

Для локального запуска без Compose выполните `set -a && source .env && set +a`, затем `uvicorn src.api:app --port 18004`. По умолчанию создаётся SQLite-файл nba.db. Переменная DATABASE_URL позволяет выбрать другую БД.
