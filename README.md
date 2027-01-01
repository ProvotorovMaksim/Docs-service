# Docs Service — генерация PDF из событий Kafka

## Назначение проекта

Формирует PDF-документы из HTML-шаблонов и данных, полученных от других компонентов системы.

## Функциональность

Читает сообщения Kafka, разбирает шаблон и контекст, рендерит HTML в Jinja2 и сохраняет PDF через WeasyPrint, публикует результат.

## Архитектура

`main.py` запускает `kafka_consumer.py`. `document_generator.py` отвечает за преобразование данных, `kafka_producer.py` отправляет путь к файлу. Чтение и запись настроены на `multi-partition`. База данных отсутствует.

### С чего начать чтение кода

- [`kafka_consumer.py`](kafka_consumer.py)
- [`document_generator.py`](document_generator.py)
- [`kafka_producer.py`](kafka_producer.py)

[Граф связей Graphify](graphify-out/graph.html) · [Отчёт Graphify](graphify-out/GRAPH_REPORT.md)

Для поиска по графу из корня репозитория выполните `graphify god-nodes --top 5` или `graphify query "имя функции или модуля"`.

## Технологический стек

Python 3.11 указан в конфигурации образа, Confluent Kafka, Jinja2, WeasyPrint, Pydantic Settings, Docker Compose.

## Технические решения

Jinja2 использует StrictUndefined. В результате возвращается путь к локальному файлу, поэтому для чтения другим процессом нужно общее хранилище или отдельная доставка.

## Запуск проекта

Задайте `KAFKA_BROKER_URL`, подготовьте брокер и топик `multi-partition`. Для локального запуска нужны Python и системные библиотеки WeasyPrint. Установите зависимости командой `python -m pip install -r requirements.txt`, затем выполните `python -m main`. В `dockerfile` базовый образ указан как `python3.11-slim`. TODO — уточнить рабочий образ и добавить Compose в Git. Миграций нет.

## Примеры API

HTTP API отсутствует. Пример входного JSON для генератора приведён ниже. Для изолированной ручной проверки используйте демонстрационный вызов в `python document_generator.py`.

```json
{"template":"<h1>{{ title }}</h1>","context":{"title":"Демонстрационный документ"}}
```

## Тестирование

В исходниках проекта отдельный набор автоматических тестов не обнаружен. Для ручной проверки используйте сценарий из раздела «Примеры API» на тестовой инфраструктуре.

## Ограничения и дальнейшее развитие

Разделить каналы заданий и результатов, ограничить допустимые шаблоны и пути, согласовать способ передачи PDF.

## Мой вклад

TODO — описать свою роль, реализованные компоненты и принятые технические решения.

[Технический обзор проекта](PROJECT_REVIEW.md)

## v4 integration worker
Start main.py only with BILLING_TEST=yes, internal kafka:9092, one replica and a private persistent /state (0700). Seed docs-v4 offsets at the agreed cutover before startup. The old multi-partition stream is retired and must never be replayed. No HTTP access, untrusted templates, client output paths or fiscal receipts. Only the synthetic template is accepted. Do not mount the legacy generator as a service.

docs.request.v1 accepts docs.request, schema_version 1, UUID event_id and correlation_id, data containing UUID operation_id and template synthetic. The SQLite transaction records the request, private PDF and pending docs.result before offset commit. docs.result.v1 carries only the operation and status plus causation and correlation identifiers. Dedupe downstream by event_id after ambiguous ACK. Stop on malformed requests and inspect the partition before resuming. Never roll back to the mixed topic. Back up the entire private state while stopped.

Run python -m pytest test_documents.py with requirements.txt and WeasyPrint native dependencies. Three tests passed with local PDF generation and mock ACK. Broker integration still required.
