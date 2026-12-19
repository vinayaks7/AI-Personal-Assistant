# API documentation

Base URL: `/api/v1/`. Live docs: `/api/v1/docs/` (Swagger) and `/api/v1/redoc/`. Schema: `/api/v1/schema/`.

Authenticated endpoints need `Authorization: Bearer <access_token>`.

## Error format
```json
{"error": {"code": "validation_error", "message": "Invalid input.", "details": {"title": ["This field may not be blank."]}}}
```
Common codes: `validation_error` (400), `unauthorized` (401), `not_found` (404), `method_not_allowed` (405), `server_error` (500).

## Health
| Method | Path | Auth | Notes |
|---|---|---|---|
| GET | `/health/` | No | 200 when the DB responds, 503 otherwise |

## Auth
| Method | Path | Body | Response |
|---|---|---|---|
| POST | `/auth/token/` | `username`, `password` | `access`, `refresh` |
| POST | `/auth/token/refresh/` | `refresh` | new `access`, rotated `refresh` |
| POST | `/auth/token/blacklist/` | `refresh` | 200, token revoked |

## Profile
| Method | Path | Notes |
|---|---|---|
| GET | `/profile/` | Returns `display_name`, `timezone` |
| PUT | `/profile/` | Full update. `timezone` must be a valid IANA zone. |

## Preferences
| Method | Path | Notes |
|---|---|---|
| GET | `/preferences/` | Returns report times, days, escalation, interface |
| PUT | `/preferences/` | `weekly_report_day` 0-6, `monthly_report_day` 1-28 |

## Tasks
| Method | Path | Notes |
|---|---|---|
| GET | `/tasks/` | Paginated (`page_size` up to 100). Only the caller's tasks. |
| POST | `/tasks/` | Create. Owner is set from the token. |
| GET | `/tasks/{id}/` | 404 for other users' tasks |
| PATCH | `/tasks/{id}/` | Partial update. Setting `status` to `done` sets `completed_at`. |
| DELETE | `/tasks/{id}/` | 204. Activity log keeps the title in metadata. |

Task fields: `id`, `title`, `description`, `status` (`todo`, `in_progress`, `done`, `cancelled`), `priority` (`low`, `medium`, `high`, `urgent`), `scheduled_at`, `due_at`, `estimated_duration_minutes`, `actual_duration_minutes`, `recurrence_rule` (must start with `FREQ=`), `completed_at`, `created_at`, `updated_at`.

List filters: `status`, `priority`, `due_after`, `due_before`, `scheduled_after`, `scheduled_before` (ISO 8601). Ordering: `ordering` with `created_at`, `updated_at`, `due_at`, `scheduled_at`, `priority`, `status`, `title`. Default `-created_at`.

## WhatsApp
See [WhatsApp setup](WHATSAPP_SETUP.md) for Meta configuration.

| Method | Path | Notes |
|---|---|---|
| GET | `/whatsapp/webhook/` | Meta verification. Returns `hub.challenge` as text when `hub.verify_token` matches, otherwise 403. |
| POST | `/whatsapp/webhook/` | Receives messages and status updates. Requires a valid `X-Hub-Signature-256` header (HMAC-SHA256 with the app secret). 200 on success, 400 malformed JSON, 403 bad signature, 503 app secret not configured. Duplicates are ignored. |

No user-facing endpoints. Outbound sending is available only through the `send_test_whatsapp_message` management command.

