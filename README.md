Техническое задание. Ссылка: https://drive.google.com/file/d/1vOMzpC2Bms8RvUU6rjuPx9_CJgflRhbs/view

# Approval Service

Approval Service — это backend-сервис для согласования внешних сущностей по их идентификаторам. Проект реализован на FastAPI, SQLAlchemy Async, PostgreSQL и поддерживает локальный запуск через Docker Compose.

## Auth-заглушка

Для локального тестирования сервис использует простую auth-заглушку через HTTP-заголовки.

Обязательные заголовки:
- X-User-Id: идентификатор пользователя, например `user-1`
- X-Workspace-Id: идентификатор воркспейса, например `workspace-1`
- X-User-Permissions: список прав через запятую, например `approval:create,approval.read,approval:decide,approval:cancel`

Дополнительный заголовок:
- Idempotency-Key: используется для защиты от повторного создания заявки. Если один и тот же ключ отправить повторно для того же workspace, сервис вернет уже созданную заявку, а не создаст дубль.

## Локальный запуск через Docker Compose

1. Установите Docker и Docker Compose.
2. Перейдите в корень проекта:

```bash
cd approval-service
```

3. Запустите контейнеры:

```bash
docker-compose up --build
```

4. После старта сервис будет доступен по адресу:
- API: http://localhost:8000
- PostgreSQL: localhost:5432

5. Health-check:

```bash
curl http://localhost:8000/health
curl http://localhost:8000/ready
```

## Примеры запросов

### Создание заявки

```bash
curl -X POST http://localhost:8000/api/v1/workspaces/workspace-1/approval-requests \
  -H "X-User-Id: user-1" \
  -H "X-Workspace-Id: workspace-1" \
  -H "X-User-Permissions: approval:create,approval.read,approval:decide,approval:cancel" \
  -H "Idempotency-Key: req-1" \
  -H "Content-Type: application/json" \
  -d '{
    "sourceType": "publication",
    "sourceId": "source-123",
    "title": "Review this content",
    "description": "Please review",
    "reviewerUserIds": ["reviewer-1"]
  }'
```

### Согласование заявки

```bash
curl -X POST http://localhost:8000/api/v1/workspaces/workspace-1/approval-requests/{request_id}/approve \
  -H "X-User-Id: user-1" \
  -H "X-Workspace-Id: workspace-1" \
  -H "X-User-Permissions: approval:create,approval.read,approval:decide,approval:cancel" \
  -H "Content-Type: application/json" \
  -d '{
    "comment": "Approved"
  }'
```

### Отклонение заявки

```bash
curl -X POST http://localhost:8000/api/v1/workspaces/workspace-1/approval-requests/{request_id}/reject \
  -H "X-User-Id: user-1" \
  -H "X-Workspace-Id: workspace-1" \
  -H "X-User-Permissions: approval:create,approval.read,approval:decide,approval:cancel" \
  -H "Content-Type: application/json" \
  -d '{
    "reason": "Brand tone is wrong"
  }'
```

### Отмена заявки

```bash
curl -X POST http://localhost:8000/api/v1/workspaces/workspace-1/approval-requests/{request_id}/cancel \
  -H "X-User-Id: user-1" \
  -H "X-Workspace-Id: workspace-1" \
  -H "X-User-Permissions: approval:create,approval.read,approval:decide,approval:cancel" \
  -H "Content-Type: application/json" \
  -d '{
    "reason": "Draft was removed"
  }'
```

## Запуск автотестов

Локально:

```bash
pytest -q
```

Через Docker Compose:

```bash
docker-compose exec web pytest -q
```

## Примечания

- Все успешные изменения создают запись в audit_logs.
- Каждое изменение также добавляет событие в outbox_events для будущей интеграции с брокерами.
- В публичные данные не попадают секреты, токены и raw payload.
