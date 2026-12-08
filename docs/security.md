# Лабораторная работа 7: безопасность и Kubernetes

Основа — ЛР6: FastAPI gateway, storage и PostgreSQL. Сохранены существующие тесты, проверки и Dockerfile. Изменения ЛР7 разделены коммитами «дефект → находка → исправление»; демонстрационные данные не являются настоящими ключами.

## Находки

| Дефект | Инструмент и правило | Исправление | Защита в будущем |
|---|---|---|---|
| В демонстрационном коде `shell=True` и конкатенация с вводом | Bandit B602, CWE-78, High | Список аргументов и вызов без оболочки; `--` отделяет аргумент от опций | Bandit `-ll` в CI, проверка границ доверенного ввода |
| `requests==2.19.1`, неиспользуемая демонстрационная зависимость | pip-audit, в том числе PYSEC-2018-28 и PYSEC-2023-74 | Удалена целиком, поскольку проект её не использует | Регулярный pip-audit, закрепление и обновление зависимостей с проверкой CVE |
| Публичный пример AWS Access Key в демонстрационном файле | detect-secrets, AWS Access Key | Файл удалён; настройки БД передаются через переменные окружения и Secret | Сканирование отслеживаемых файлов; реальные секреты не хранить в коде или Git |

Результаты находятся в `docs/evidence/`. Для воспроизводимого SCA до исправления проверялась демонстрационная зависимость отдельно командой `pip-audit --disable-pip --no-deps -r <file>`; повторная проверка — по корневому `requirements.txt` с транзитивными зависимостями. Результат поиска секретов приведён в JSON: detect-secrets по умолчанию не возвращает ненулевой код при находках, поэтому в CI используется `scripts/check_secrets.py`, который разбирает `results` и завершает работу с кодом 1 при непустом результате. Находка в демонстрационном файле проверялась непосредственно `detect-secrets scan`.

Секреты сканируются в текущих отслеживаемых файлах, а не во всей истории: демонстрационный ключ намеренно остался в старом коммите. Удаление файла не удаляет его из истории. При настоящей утечке ключ следует немедленно отозвать и перевыпустить; при необходимости отдельно очистить историю. Исключение `pragma: allowlist secret` относится только к заведомо учебным паролям PostgreSQL из ЛР6 в CI и `.env.example`, их нельзя использовать для реальных данных. Логи сканеров исключены из проверки, поскольку описывают учебные находки.

## Локальные проверки

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
pip install bandit pip-audit detect-secrets
bandit -r storage/app api-gateway/app -ll
pip-audit -r requirements.txt
python scripts/check_secrets.py
```

Зависимости ЛР6 не зафиксированы полностью: поэтому повторяемость и отсутствие CVE в будущих версиях не гарантируются; для полноценного пиннинга нужен lock-файл, включающий транзитивные зависимости. Аудит в CI запускается при каждом push/PR, сборка образов зависит от проверок и security job.

## Kubernetes: запуск на minikube

Необходимы Docker, minikube и kubectl. Образы собираются по Dockerfile из ЛР6 и загружаются в локальный кластер; `imagePullPolicy: Never` специально рассчитана на такой запуск.

```sh
minikube start
docker build -t storage:lab7 ./storage
docker build -t api-gateway:lab7 ./api-gateway
minikube image load storage:lab7
minikube image load api-gateway:lab7
kubectl apply -f k8s/
# Для локального стенда задайте новый пароль без специальных URL-символов.
read -rs -p 'Postgres password: ' DB_PASSWORD; echo
kubectl create secret generic smart-home-secret \
  --from-literal=POSTGRES_PASSWORD="$DB_PASSWORD" \
  --from-literal=ST_DATABASE_URL="postgresql://appuser:${DB_PASSWORD}@db:5432/appdb" \
  --dry-run=client -o yaml | kubectl apply -f -
unset DB_PASSWORD
kubectl rollout status deployment/db --timeout=180s
kubectl rollout status deployment/storage --timeout=180s
kubectl rollout status deployment/api-gateway --timeout=180s
kubectl get pods,svc
kubectl port-forward svc/api-gateway 8000:8000
# В другом терминале:
curl http://localhost:8000/health
```

Пароль передаётся в аргументах локальной команды kubectl; для производственной среды используйте подходящий менеджер секретов. Secret не шифруется автоматически только потому, что его данные представлены в base64. БД в этой учебной конфигурации не имеет постоянного тома, а storage из ЛР6 после проверки подключения использует in-memory репозиторий; данные не переживают перезапуск. Значения из примера не предназначены для production.

Кластер здесь не запускался: Docker, kubectl и minikube отсутствуют. Выводы `kubectl get pods,svc` и `curl` необходимо получить на машине с кластером и приложить к отчёту; они не подменяются вымышленными результатами.
