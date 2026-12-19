# Architecture

## Overview
A Django REST Framework backend with domain apps and a thin HTTP layer. Business logic sits in services. The frontend (Next.js) calls the API with JWT bearer tokens.

```mermaid
flowchart LR
    FE[Next.js frontend] -->|JWT Bearer| API[Django REST API /api/v1]
    API --> Views
    Views --> Serializers
    Views --> Services
    Services --> Models
    Services --> Activity[record_activity]
    Models --> DB[(PostgreSQL / Supabase)]
```

## Apps
| App | Responsibility |
|---|---|
| `apps.common` | Base models, pagination, exception envelope, health view, shared update helpers |
| `apps.accounts` | `UserProfile`, profile API, defaults created on user creation |
| `apps.preferences` | `UserPreference`, preferences API |
| `apps.tasks` | `Task`, task CRUD with filters and ordering |
| `apps.activity` | `ActivityLog` audit trail written by services |

## Request flow
1. JWT authentication identifies the user.
2. Views scope querysets to `request.user`.
3. Serializers validate field and cross-field rules.
4. Services apply the change in a transaction and record an activity entry.
5. Errors are wrapped in `{"error": {"code", "message", "details"}}`.

## Auth
- Access tokens last 15 minutes. Refresh tokens last 7 days.
- Refresh rotates the token and blacklists the previous one.

## Configuration
- Settings are read from environment variables via django-environ (`backend/.env`).
- `config.settings_test` forces SQLite for the test suite.
- Secure cookies and HSTS apply when `DEBUG` is off.

## Database
- UUID primary keys on all models.
- Check constraints enforce valid task state and date ordering.
- `ActivityLog.task` uses `SET_NULL` so history survives task deletion.
- See [database-schema.md](database-schema.md).

## Testing
- pytest with pytest-django, run against SQLite.
- Covers health, auth, profile, preferences, task API, constraints, error envelope, and schema.
