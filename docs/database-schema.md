# Database schema

```mermaid
erDiagram
    USER ||--|| USER_PROFILE : has
    USER ||--|| USER_PREFERENCE : has
    USER ||--o{ TASK : owns
    USER ||--o{ ACTIVITY_LOG : generates
    TASK ||--o{ ACTIVITY_LOG : referenced_by

    USER {
        int id PK
        string username
        string email
    }
    USER_PROFILE {
        uuid id PK
        int user_id FK "unique"
        string display_name
        string timezone "default Asia/Kolkata"
        datetime created_at
        datetime updated_at
    }
    USER_PREFERENCE {
        uuid id PK
        int user_id FK "unique"
        time daily_report_time "default 21:00"
        smallint weekly_report_day "0-6, default 6"
        time weekly_report_time "default 18:00"
        smallint monthly_report_day "1-28, default 1"
        time monthly_report_time "nullable"
        string escalation_level "low|moderate|high"
        string preferred_interface "whatsapp|web"
        datetime created_at
        datetime updated_at
    }
    TASK {
        uuid id PK
        int user_id FK
        string title
        text description
        string status "todo|in_progress|done|cancelled"
        string priority "low|medium|high|urgent"
        datetime scheduled_at "nullable"
        datetime due_at "nullable"
        int estimated_duration_minutes "nullable, >= 0"
        int actual_duration_minutes "nullable, >= 0"
        string recurrence_rule "RRULE body, optional"
        datetime completed_at "nullable"
        datetime created_at
        datetime updated_at
    }
    ACTIVITY_LOG {
        uuid id PK
        int user_id FK
        uuid task_id FK "nullable, SET NULL"
        string activity_type
        string description
        json metadata
        datetime created_at
    }
```

## Constraints
- `task_done_requires_completed_at`: a `done` task must have `completed_at`.
- `task_due_not_before_scheduled`: `due_at` must not be earlier than `scheduled_at` when both are set.
- `preference_weekly_day_range`: `weekly_report_day` is 0 to 6.
- `preference_monthly_day_range`: `monthly_report_day` is 1 to 28.
- Every user-owned table cascades on user delete.

## Indexes
- `task (user, status)`, `task (user, due_at)`, `task (user, scheduled_at)`.
- `activity_log (user, -created_at)`, `activity_log (user, activity_type)`.
