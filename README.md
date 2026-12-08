# Лабораторная работа № 7: DevSecOps и Kubernetes

Проект «Умный дом» выполнен на основе лабораторной работы № 6. Он состоит из двух сервисов на FastAPI — `api-gateway` и `storage` — и базы PostgreSQL. Для лабораторной работы № 7 добавлены проверки безопасности и манифесты Kubernetes.

## Что требовалось сделать

1. Взять за основу приложение из ЛР4 или ЛР6.
2. Добавить в CI отдельные проверки безопасности:
   - **SAST** — анализ исходного кода с помощью Bandit;
   - **SCA** — поиск уязвимостей в зависимостях с помощью pip-audit;
   - **поиск секретов** — обнаружение потенциальных секретов с помощью detect-secrets.
3. Намеренно внести дефекты разных классов, запустить сканеры, исправить проблемы и сохранить доказательства «до/после» и историю коммитов.
4. Подготовить Kubernetes-манифесты: Deployment, Service, ConfigMap и Secret. Добавить проверки готовности и работоспособности, а также ограничения ресурсов.
5. Развернуть приложение в локальном кластере minikube или kind, проверить его через `kubectl` и `curl` и приложить фактический вывод к отчёту.
6. Описать находки, способы исправления и дальнейшую защиту в `docs/security.md`.

## Архитектура

```text
Клиент → api-gateway:8000 → storage:8001 → проверка подключения к PostgreSQL:5432
```

- **api-gateway** — принимает запросы клиента и обращается к сервису storage.
- **storage** — обрабатывает операции с устройствами и при запуске проверяет соединение с PostgreSQL.
- **db** — PostgreSQL.

> В реализации ЛР6 данные устройств хранятся в памяти `storage` через `InMemoryDeviceRepository`; подключение к PostgreSQL проверяется при старте, но устройства в ней не сохраняются. После перезапуска storage данные в памяти теряются.

## Что добавлено

- В `.github/workflows/ci.yml` добавлена отдельная job `security` с проверками Bandit, pip-audit и detect-secrets. Сборка Docker-образов зависит от прохождения обычных проверок и job безопасности.
- Скрипт `scripts/check_secrets.py` анализирует результат detect-secrets и возвращает ненулевой код, если найдены потенциальные секреты. Сканируются текущие отслеживаемые файлы Git; история коммитов этим скриптом не проверяется. Каталог `docs/evidence/` исключён, так как содержит результаты демонстрационных находок.
- Добавлен корневой `requirements.txt`, подключающий зависимости обоих сервисов.
- В каталоге `k8s/` подготовлены Deployment и Service для сервисов и базы, ConfigMap и заготовка Secret.
- В `docs/security.md` описаны обнаруженные проблемы, исправления и инструкции по Kubernetes. В `docs/evidence/` сохранены результаты сканеров.

### Продемонстрированные дефекты

| Дефект | Проверка | Исправление |
| --- | --- | --- |
| Вызов команды с `shell=True` и внешним аргументом | Bandit: правило **B602** | Передача аргументов списком без оболочки |
| Неиспользуемая зависимость `requests==2.19.1` с известными уязвимостями | pip-audit: в том числе **PYSEC-2018-28** и **PYSEC-2023-74** | Уязвимая неиспользуемая зависимость удалена |
| Учебный пример идентификатора AWS Access Key в коде | detect-secrets: **AWS Access Key** | Демонстрационный файл удалён; чувствительные настройки задаются вне кода |

Пример ключа был демонстрационным, не настоящим секретом. При реальной утечке необходимо отозвать и перевыпустить ключ: удаление файла не удаляет его из истории Git.

## Установка зависимостей

Из корня проекта:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install pytest bandit pip-audit detect-secrets
```

На Windows используйте `.venv\Scripts\activate` вместо `source .venv/bin/activate`.

Зависимости исходного проекта полностью не закреплены. Для воспроизводимой установки в дальнейшем следует создать lock-файл с прямыми и транзитивными версиями. Проверка pip-audit требует доступа к базе уязвимостей.

## Проверки безопасности

Запускайте из корня Git-репозитория:

```bash
# SAST: проверка исходного кода, порог Medium и выше
bandit -r storage/app api-gateway/app -ll

# SCA: проверка зависимостей
pip-audit -r requirements.txt

# Поиск потенциальных секретов в отслеживаемых файлах
python scripts/check_secrets.py
```

**Результаты ранее выполненных проверок:**

- Bandit после исправления завершился с кодом `0` при пороге `-ll`. В статистике остались три находки уровня Low; они не блокируют проверку при выбранном пороге.
- pip-audit после исправления сообщил `No known vulnerabilities found` и завершился с кодом `0`. Результат относится к разрешённым версиям и состоянию базы на момент проверки.
- Проверка секретов после исправления сообщила `No secrets detected.`

Логи находятся в `docs/evidence/`. Для демонстрации SCA до исправления уязвимая версия `requests` проверялась отдельно с `--disable-pip --no-deps`; полный аудит исправленного проекта выполнен по корневому `requirements.txt`.

## Тесты

Тесты сервисов запускаются по отдельности, чтобы не возникал конфликт пакетов с одинаковым именем `app`.

### API Gateway

```bash
cd api-gateway
GW_HOST=127.0.0.1 \
GW_PORT=8000 \
GW_STORAGE_BASE_URL=http://localhost:8001 \
GW_STORAGE_TIMEOUT_S=5.0 \
pytest -q
cd ..
```

**Проверено:** ранее тесты gateway прошли: `9 passed`. В используемом окружении также выводилось предупреждение о совместимости Starlette и HTTPX.

### Storage

Для запуска тестов storage в соответствии с настройками ЛР6 необходима доступная PostgreSQL и строка подключения к ней. Пример для локальной базы:

```bash
cd storage
ST_HOST=127.0.0.1 \
ST_PORT=8001 \
ST_DATABASE_URL="$ST_DATABASE_URL" \
pytest -q
cd ..
```

Перед запуском задайте переменную окружения `ST_DATABASE_URL` со строкой подключения к своей локальной базе, не записывая реальный пароль в Git. **Полный запуск тестов storage с PostgreSQL в среде подготовки не подтверждён** — выполните его на своей машине или проверьте результат CI.

### Дополнительные проверки из ЛР6

```bash
pip install ruff mypy
ruff check storage api-gateway
mypy storage/app api-gateway/app
```

Результаты этих проверок и полного GitHub Actions в текущей среде отдельно не подтверждались.

## Запуск через Docker Compose

```bash
cp .env.example .env
docker compose up --build -d
docker compose ps
curl http://localhost:8000/health
curl http://localhost:8001/health
```

Для остановки:

```bash
docker compose down
```

Значения в `.env.example` предназначены только для локального учебного запуска. Не используйте их в production и не публикуйте настоящие пароли.

## Запуск в minikube

Необходимы Docker, minikube и kubectl. Образы собираются из Dockerfile ЛР6 и загружаются в кластер:

```bash
minikube start

docker build -t storage:lab7 ./storage
docker build -t api-gateway:lab7 ./api-gateway
minikube image load storage:lab7
minikube image load api-gateway:lab7

kubectl apply -f k8s/
```

Затем создайте значения локального Secret. Используйте новый учебный пароль без специальных URL-символов:

```bash
read -rs -p 'Postgres password: ' DB_PASSWORD; echo
kubectl create secret generic smart-home-secret \
  --from-literal=POSTGRES_PASSWORD="$DB_PASSWORD" \
  --from-literal=ST_DATABASE_URL="postgresql://appuser:${DB_PASSWORD}@db:5432/appdb" \
  --dry-run=client -o yaml | kubectl apply -f -
unset DB_PASSWORD
```

Дождитесь готовности и проверьте сервис:

```bash
kubectl rollout status deployment/db --timeout=180s
kubectl rollout status deployment/storage --timeout=180s
kubectl rollout status deployment/api-gateway --timeout=180s
kubectl get pods,svc

kubectl port-forward svc/api-gateway 8000:8000
```

В другом терминале:

```bash
curl http://localhost:8000/health
```

Ожидаемый ответ: `{"status":"ok"}`. Для отчёта сохраните **фактический** вывод `kubectl get pods,svc` и `curl` после запуска. В среде подготовки Docker, kubectl и minikube отсутствовали, поэтому развёртывание и этот ответ пока не подтверждены.

Пароль в приведённой учебной команде передаётся как аргумент процесса `kubectl`. Для production следует использовать подходящий менеджер секретов и настроить права доступа. Kubernetes Secret не является шифрованием сам по себе. PostgreSQL в учебном манифесте не использует постоянный том.

## Структура проекта

```text
api-gateway/            # API-шлюз, Dockerfile и тесты
storage/                # Сервис storage, Dockerfile и тесты
k8s/                    # Kubernetes-манифесты
docs/security.md        # Разбор безопасности и запуск Kubernetes
docs/evidence/          # Результаты проверок до и после исправлений
scripts/check_secrets.py # Проверка результата detect-secrets
.github/workflows/ci.yml # CI и проверки безопасности
requirements.txt        # Зависимости обоих сервисов
docker-compose.yml      # Локальный запуск из ЛР6
```

## Что ещё необходимо для сдачи

- Опубликовать репозиторий с историей коммитов на требуемой преподавателем платформе. В задании указан GitFlic; исходная ЛР6 предоставлена на GitHub.
- Запустить CI в опубликованном репозитории и убедиться, что проверки проходят.
- Выполнить развёртывание в локальном Kubernetes и приложить реальные выводы `kubectl get pods,svc` и `curl`.
- При необходимости отдельно проверить всю Git-историю на секреты и добавить lock-файл зависимостей.
