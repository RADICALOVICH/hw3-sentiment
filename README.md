# Итоговый проект. Анализ тональности в Kubernetes

Сервис на Java 21 и Spring Boot 3.5.16 классифицирует русские и английские тексты. Двухузловой Minikube запускает три реплики, Traefik маршрутизирует запросы к /api, HPA меняет число реплик по CPU, Prometheus собирает метрики Actuator, Grafana показывает нагрузку и масштабирование.

## Отчёты и презентация

- [Технический отчёт](<docs/Отчёт HW3. Анализ тональности в Kubernetes.pdf>)
- [Аналитический отчёт](<docs/Аналитический отчёт. ИИ и контейнеризация.pdf>)
- [Презентация](<docs/Презентация HW3. Анализ тональности.pdf>)

Скриншоты и вывод команд включены в технический отчёт.

## Подготовка и запуск

Нужны запущенный Docker, Minikube, kubectl, Helm 3, Maven, JDK 21, Python 3 и curl. Для Minikube 1.39.0 и Kubernetes 1.35.2 на macOS ARM64 использовался kubectl 1.35.2. Инструкции по установке Minikube есть в [официальной документации](https://minikube.sigs.k8s.io/docs/start/). На проверенной машине Docker Desktop выделял виртуальной машине около 7,65 ГиБ памяти. Скрипт передаёт Minikube `--cpus=4 --memory=4608mb --nodes=2`. На машине с большим запасом памяти можно задать `HW3_MEMORY=8192mb` при первом запуске.

Из корня репозитория:

```bash
./deploy.sh
./ports.sh
```

Оставьте `ports.sh` запущенным. В другом терминале:

```bash
./verify.sh
./scale-test.sh
```

Все команды используют профиль и контекст `hw3-sentiment` с отдельным kubeconfig. Состояние лежит в `/tmp/hw3-sentiment`. Для другого пути установите одинаковое значение `HW3_STATE_DIR` для всех команд. Скрипты также находят Minikube, kubectl и Helm в подпапке `bin` этого каталога, если они были установлены локально для проекта.

Скрипт развёртывания загружает образ на узлы, включает metrics-server и устанавливает Traefik 37.4.0 и kube-prometheus-stack 94.2.2 через Helm. Образ можно собрать отдельно через `./build.sh`. Скрипт проверяет лимит 150 000 000 байт по `docker image inspect`.

## API и маршруты

```bash
curl -fsS -G -H 'Host: sentiment.local' --data-urlencode 'text=hello' \
  http://127.0.0.1:18088/api/sentiment

curl -fsS -G -H 'Host: sentiment.local' --data-urlencode 'text=мне не понравился фильм' \
  http://127.0.0.1:18088/api/sentiment
```

Формат ответа — `{"sentiment":"positive"}`, `{"sentiment":"negative"}` или `{"sentiment":"neutral"}`. Имя пода доступно в заголовке `X-Served-By`. Отсутствующий, пустой или превышающий 2048 символов параметр возвращает HTTP 400. Путь /api на хосте sentiment.local обслуживает Traefik. Цели маршрута берутся из Service sentiment.

У Service есть второй маршрут, напрямую через LoadBalancer. В отдельном терминале запустите `bash -c 'source ./env.sh; mk tunnel'`. Пока туннель работает, выполните из корня репозитория `bash -c 'source ./env.sh; k -n hw3 get svc sentiment'` и возьмите адрес из столбца `EXTERNAL-IP`. На macOS с Docker стенд принимал запросы по `http://127.0.0.1:8080/api/sentiment?text=hello`. Minikube также обнаруживает Ingress и может запросить привилегии для 80/443. Для Ingress в этой работе используется отдельный локальный порт 18088 из `ports.sh`.

## Модель и тест

Классификатор обучается при запуске из `app/src/main/resources/train.tsv`. Это 90 вручную составленных учебных фраз, по 30 на класс. Модель использует частоты слов и пар соседних слов с лапласовским сглаживанием. При полностью неизвестном словаре возвращается neutral. Модель загружается один раз на под и не использует внешние API.

В `demo/check-cases.tsv` 18 демонстрационных примеров. В итоговом прогоне 17 совпали с ожидаемой разметкой. Это проверка поведения сервиса на конкретных фразах, а для оценки качества на пользовательских текстах нужна независимая выборка.

`verify.sh` проверяет HTTP-ответы и три разных пода в ответах Ingress, затем до 120 секунд ждёт, пока Prometheus соберёт нужные метрики. Тайм-аут в секундах задаётся через `HW3_METRICS_TIMEOUT`. `scale-test.sh` начинает с трёх готовых реплик, отправляет обычные запросы классификации к локальному Ingress, ждёт готовности дополнительных реплик и возврата к трём после остановки нагрузки. По умолчанию нагрузка длится 130 секунд с 24 параллельными клиентами. Настройки доступны через `HW3_LOAD_SECONDS` и `HW3_LOAD_WORKERS`.

## Мониторинг

| Компонент | Локальный адрес |
|---|---|
| Grafana, дашборд HW3 | [Анализ тональности](http://127.0.0.1:13003/d/hw3-sentiment) |
| Prometheus | [Цели сбора](http://127.0.0.1:19093/targets?scrapePool=podMonitor%2Fhw3%2Fsentiment%2F0) |

Пользователь Grafana — `admin`. Пароль хранится в Kubernetes Secret:

```bash
bash -c 'source ./env.sh; k -n hw3-monitoring get secret hw3-monitoring-grafana \
  -o jsonpath="{.data.admin-password}"' | openssl base64 -d -A
printf '\n'
```

PodMonitor опрашивает порт 9091 каждого пода по пути `/actuator/prometheus` раз в 5 секунд. Grafana показывает запросы и ошибки, p95 времени модели, классы, CPU процесса, готовые и целевые реплики, число доступных целей сбора. HPA использует Resource Metrics API от metrics-server. Его проценты относятся к CPU request 50m, а график процесса использует отдельную метрику Micrometer.

## Структура исходников

- `app/` — Java-код, данные модели и Dockerfile.
- `k8s/` — Deployment, LoadBalancer, Ingress, HPA и PodMonitor.
- `monitoring/` — Helm values и дашборд Grafana.
- `demo/` — данные и программы проверок.

Для остановки профиля используйте `bash -c 'source ./env.sh; mk stop'`.
