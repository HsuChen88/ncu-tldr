# Database Design

This document describes the complete database schema for NCU-TLDR.  
Update this file whenever a migration adds, removes, or alters a table or column.

---

## Entity-Relationship Diagram

```mermaid
erDiagram

    %% ─────────────────────────────────────────
    %% Auth & User Identity
    %% ─────────────────────────────────────────

    users {
        UUID        id                  PK  "gen_random_uuid()"
        VARCHAR255  email               UK  "NOT NULL"
        TEXT        hashed_password         "NOT NULL"
        BOOLEAN     email_verified          "NOT NULL, default false"
        VARCHAR100  display_name            "NOT NULL"
        BOOLEAN     is_active               "NOT NULL, default true"
        BOOLEAN     is_admin                "NOT NULL, default false"
        TIMESTAMPTZ created_at              "NOT NULL, default now()"
    }

    refresh_tokens {
        UUID        id          PK  "gen_random_uuid()"
        UUID        user_id     FK  "NOT NULL → users.id CASCADE"
        VARCHAR64   token_hash  UK  "NOT NULL"
        TIMESTAMPTZ expires_at      "NOT NULL"
        TIMESTAMPTZ revoked_at      "nullable"
        TIMESTAMPTZ created_at      "NOT NULL, default now()"
    }

    email_verification_tokens {
        UUID        id          PK  "gen_random_uuid()"
        UUID        user_id     FK  "NOT NULL → users.id CASCADE"
        VARCHAR36   token       UK  "NOT NULL"
        TIMESTAMPTZ expires_at      "NOT NULL"
        TIMESTAMPTZ used_at         "nullable"
    }

    %% ─────────────────────────────────────────
    %% Course Catalog
    %% ─────────────────────────────────────────

    colleges {
        INT         id      PK
        VARCHAR20   code    UK  "NOT NULL"
        VARCHAR100  name        "NOT NULL"
    }

    departments {
        INT         id          PK
        VARCHAR20   code        UK  "NOT NULL"
        VARCHAR100  name            "NOT NULL, not unique"
        INT         college_id  FK  "NOT NULL → colleges.id CASCADE"
    }

    teachers {
        INT     id      PK
        TEXT    name    UK  "NOT NULL"
    }

    courses {
        INT         id                  PK  "autoincrement"
        TEXT        class_no            UK  "NOT NULL, UK with teacher_key"
        TEXT        subject_code            "NOT NULL, indexed"
        TEXT        section                 "NOT NULL"
        TEXT        teacher_key         UK  "NOT NULL, UK with class_no"
        TEXT        title                   "NOT NULL"
        SMALLINT    credit                  "NOT NULL, >= 0"
        TEXT        password_card           "NOT NULL, default 'NONE'"
        ENUM        course_type             "NOT NULL: REQUIRED | ELECTIVE"
        TEXT        syllabus_objectives     "nullable"
        TEXT        syllabus_content        "nullable"
        TEXT        syllabus_grading        "nullable"
        INT         latest_external_id      "nullable, not unique"
        TEXT        last_semester           "nullable"
        TIMESTAMPTZ updated_at              "NOT NULL, default now()"
    }

    course_teachers {
        INT         course_id   PK  "FK → courses.id CASCADE"
        INT         teacher_id  PK  "FK → teachers.id CASCADE"
        SMALLINT    sort_order      "nullable, default 0"
    }

    course_departments {
        INT     course_id       PK  "FK → courses.id CASCADE"
        INT     department_id   PK  "FK → departments.id CASCADE"
    }

    course_colleges {
        INT     course_id   PK  "FK → courses.id CASCADE"
        INT     college_id  PK  "FK → colleges.id CASCADE"
    }

    course_times {
        INT         id          PK  "autoincrement"
        INT         course_id   FK  "NOT NULL → courses.id CASCADE"
        SMALLINT    day             "NOT NULL (0=Mon … 6=Sun)"
        TEXT        period          "NOT NULL (e.g. '1', '2', 'A')"
    }

    %% ─────────────────────────────────────────
    %% User-Generated Content
    %% ─────────────────────────────────────────

    reviews {
        INT         id                  PK  "autoincrement"
        INT         course_id           FK  "NOT NULL → courses.id CASCADE"
        UUID        user_id             FK  "nullable → users.id SET NULL"
        TEXT        semester                "NOT NULL"
        TEXT        content                 "nullable"
        SMALLINT    gain                    "nullable, 1–5"
        SMALLINT    high_score              "nullable, 1–5"
        SMALLINT    easiness               "nullable, 1–5"
        SMALLINT    teacher_style           "nullable, 1–5"
        INT         likes                   "NOT NULL, default 0"
        INT         dislikes                "NOT NULL, default 0"
        SMALLINT    weekly_hours            "nullable"
        TEXT        textbook                "nullable"
        BOOLEAN     is_deleted              "NOT NULL, default false"
        TIMESTAMPTZ deleted_at              "nullable"
        UUID        deleted_by_user_id  FK  "nullable → users.id SET NULL"
        TIMESTAMPTZ created_at              "NOT NULL, default now()"
        TIMESTAMPTZ updated_at              "NOT NULL, default now()"
        INT         version                 "NOT NULL, default 1"
        TEXT        moderation_status       "NOT NULL, default 'not_required'"
        JSONB       moderation_reasons      "nullable"
        INT         moderated_version       "nullable"
        TIMESTAMPTZ moderated_at            "nullable"
    }

    review_moderation_jobs {
        BIGINT      id                  PK  "identity"
        INT         review_id           FK  "NOT NULL → reviews.id CASCADE"
        INT         review_version          "NOT NULL"
        TEXT        status                  "NOT NULL, default 'pending'"
        INT         attempts                "NOT NULL, default 0"
        INT         max_attempts            "NOT NULL, default 3"
        TEXT        idempotency_key         "NOT NULL, unique"
        TEXT        input_hash              "nullable"
        TEXT        model_version           "nullable"
        TEXT        question_set_version    "nullable"
        TEXT        rule_version            "nullable"
        JSONB       judgments               "nullable"
        TEXT        outcome                 "nullable"
        JSONB       reasons                 "nullable"
        TEXT        error_code              "nullable"
        INT         prompt_tokens           "nullable"
        INT         completion_tokens       "nullable"
        NUMERIC     estimated_cost_usd      "nullable, (12,6)"
        INT         duration_ms             "nullable"
        TIMESTAMPTZ enqueued_at             "nullable"
        TIMESTAMPTZ next_attempt_at         "nullable"
        TIMESTAMPTZ started_at              "nullable"
        TIMESTAMPTZ finished_at             "nullable"
        TIMESTAMPTZ created_at              "NOT NULL, default now()"
        TIMESTAMPTZ updated_at              "NOT NULL, default now()"
    }

    review_moderation_actions {
        BIGINT      id                  PK  "identity"
        INT         review_id           FK  "NOT NULL → reviews.id CASCADE"
        INT         review_version          "NOT NULL"
        BIGINT      job_id              FK  "nullable → review_moderation_jobs.id SET NULL"
        UUID        actor_user_id       FK  "nullable → users.id SET NULL"
        TEXT        from_status             "NOT NULL"
        TEXT        to_status               "NOT NULL"
        TEXT        note                    "nullable"
        TIMESTAMPTZ created_at              "NOT NULL, default now()"
    }

    credit_adjustment_suggestions {
        BIGINT      id                  PK  "identity"
        UUID        user_id             FK  "NOT NULL → users.id CASCADE"
        INT         review_id           FK  "NOT NULL → reviews.id CASCADE"
        INT         review_version          "NOT NULL"
        BIGINT      job_id              FK  "nullable → review_moderation_jobs.id SET NULL"
        JSONB       reason_codes            "NOT NULL"
        TEXT        status                  "NOT NULL, default 'suggested'"
        UUID        decided_by_user_id  FK  "nullable → users.id SET NULL"
        TIMESTAMPTZ decided_at              "nullable"
        TEXT        decision_note           "nullable"
        UUID        revoked_by_user_id  FK  "nullable → users.id SET NULL"
        TIMESTAMPTZ revoked_at              "nullable"
        TEXT        revoke_reason           "nullable"
        TIMESTAMPTZ created_at              "NOT NULL, default now()"
        TIMESTAMPTZ updated_at              "NOT NULL, default now()"
    }

    point_ledger_entries {
        BIGINT      id                  PK  "identity"
        UUID        user_id             FK  "NOT NULL → users.id CASCADE"
        INT         amount                  "NOT NULL, <> 0"
        TEXT        reason_code             "NOT NULL"
        INT         review_id           FK  "nullable → reviews.id SET NULL"
        INT         review_version          "nullable"
        INT         course_id           FK  "nullable → courses.id SET NULL"
        BIGINT      reverses_entry_id   FK  "nullable, unique → point_ledger_entries.id"
        TEXT        revoke_source           "nullable"
        TEXT        note                    "nullable"
        UUID        created_by_user_id  FK  "nullable → users.id SET NULL"
        TIMESTAMPTZ created_at              "NOT NULL, default now()"
    }

    credit_ledger_entries {
        BIGINT      id                  PK  "identity"
        UUID        user_id             FK  "NOT NULL → users.id CASCADE"
        TEXT        reason_code             "NOT NULL"
        INT         requested_delta         "NOT NULL"
        INT         applied_delta           "NOT NULL"
        INT         score_after             "NOT NULL, >= 0"
        BIGINT      suggestion_id       FK  "nullable → credit_adjustment_suggestions.id SET NULL"
        BIGINT      reverses_entry_id   FK  "nullable, unique → credit_ledger_entries.id"
        TEXT        note                    "nullable"
        UUID        created_by_user_id  FK  "nullable → users.id SET NULL"
        TIMESTAMPTZ created_at              "NOT NULL, default now()"
    }

    shop_purchases {
        BIGINT      id                  PK  "identity"
        UUID        user_id             FK  "NOT NULL → users.id CASCADE"
        TEXT        product_id              "NOT NULL"
        TEXT        product_name            "NOT NULL"
        INT         price                   "NOT NULL, > 0"
        BIGINT      ledger_entry_id     FK  "NOT NULL, unique → point_ledger_entries.id"
        UUID        request_id              "NOT NULL, unique per user"
        TIMESTAMPTZ created_at              "NOT NULL, default now()"
    }

    comments {
        INT         id                  PK  "autoincrement"
        INT         course_id           FK  "NOT NULL → courses.id CASCADE"
        UUID        user_id             FK  "nullable → users.id SET NULL"
        INT         parent_id           FK  "nullable → comments.id SET NULL"
        TEXT        content                 "NOT NULL"
        INT         likes                   "NOT NULL, default 0"
        INT         dislikes                "NOT NULL, default 0"
        BOOLEAN     is_deleted              "NOT NULL, default false"
        TIMESTAMPTZ deleted_at              "nullable"
        UUID        deleted_by_user_id  FK  "nullable → users.id SET NULL"
        TIMESTAMPTZ created_at              "NOT NULL, default now()"
    }

    wishlist {
        INT         id          PK  "autoincrement"
        INT         course_id   FK  "NOT NULL → courses.id CASCADE"
        UUID        user_id     FK  "NOT NULL → users.id CASCADE"
        TIMESTAMPTZ created_at      "NOT NULL, default now()"
    }

    posts {
        INT         id          PK  "autoincrement"
        VARCHAR32   board           "NOT NULL: 課業討論 | 考古專區 | 心情抒發 | 瞎聊 | 求職 | 留學"
        VARCHAR120  title           "NOT NULL, 1–120 trimmed"
        TEXT        content         "NOT NULL, 1–10000 trimmed"
        UUID        user_id     FK  "nullable → users.id SET NULL"
        BOOLEAN     is_demo         "NOT NULL, default false"
        TIMESTAMPTZ created_at      "NOT NULL, default now()"
    }

    review_reactions {
        UUID        user_id     PK  "FK → users.id CASCADE"
        INT         review_id   PK  "FK → reviews.id CASCADE"
        SMALLINT    reaction        "NOT NULL (+1 like / -1 dislike)"
    }

    comment_reactions {
        UUID        user_id     PK  "FK → users.id CASCADE"
        INT         comment_id  PK  "FK → comments.id CASCADE"
        SMALLINT    reaction        "NOT NULL (+1 like / -1 dislike)"
    }

    %% ─────────────────────────────────────────
    %% System
    %% ─────────────────────────────────────────

    metadata {
        INT         id                  PK  "always 1 (single-row)"
        VARCHAR32   version                 "NOT NULL"
        TIMESTAMPTZ last_update_time       "NOT NULL"
    }

    course_sync_snapshots {
        INT         id                  PK  "autoincrement"
        TEXT        content_sha256      UK  "NOT NULL, sha256 of canonical data object"
        TEXT        semester                "nullable"
        TEXT        source_version          "nullable"
        TIMESTAMPTZ source_updated_at       "nullable"
        JSONB       payload                 "NOT NULL, the file as received"
        TIMESTAMPTZ created_at              "NOT NULL, default now()"
    }

    course_sync_runs {
        INT         id                  PK  "autoincrement"
        TEXT        job_id              UK  "nullable, legacy arq job id"
        INT         snapshot_id         FK  "nullable → course_sync_snapshots.id RESTRICT"
        TEXT        stage                   "NOT NULL: fetch | import, default 'import'"
        TEXT        trigger                 "NOT NULL: scheduled | manual, default 'manual'"
        TEXT        semester                "nullable"
        TEXT        source_version          "nullable"
        TIMESTAMPTZ source_updated_at       "nullable"
        TEXT        status                  "NOT NULL: running | succeeded | unchanged | failed | rejected"
        JSONB       affected                "NOT NULL, default '{}'"
        TEXT        error_message           "nullable"
        TIMESTAMPTZ started_at              "NOT NULL, default now()"
        TIMESTAMPTZ finished_at             "nullable"
        TIMESTAMPTZ notified_at             "nullable"
    }

    error_reports {
        UUID        id                  PK  "gen_random_uuid()"
        VARCHAR36   error_id                "NOT NULL, correlation id"
        VARCHAR16   source                  "NOT NULL: user | server"
        VARCHAR16   status                  "NOT NULL, default 'new'"
        UUID        user_id             FK  "nullable → users.id SET NULL"
        TEXT        message                 "NOT NULL"
        TEXT        stack                   "nullable"
        TEXT        user_description        "nullable"
        TEXT        route                   "nullable, SPA route"
        TEXT        api_path                "nullable"
        INT         http_status             "nullable"
        TEXT        user_agent              "nullable"
        VARCHAR32   app_version             "nullable"
        TEXT        admin_note              "nullable"
        TIMESTAMPTZ created_at              "NOT NULL, default now()"
        TIMESTAMPTZ resolved_at             "nullable"
    }

    system_maintenance {
        INT         id                  PK  "always 1 (single-row)"
        VARCHAR16   mode                    "NOT NULL: off | manual | scheduled"
        TIMESTAMPTZ starts_at               "nullable; required for scheduled"
        TIMESTAMPTZ ends_at                 "nullable; required for scheduled"
        UUID        updated_by          FK  "nullable → users.id SET NULL"
        TIMESTAMPTZ updated_at              "NOT NULL, default now()"
    }

    %% ─────────────────────────────────────────
    %% Relationships
    %% ─────────────────────────────────────────

    users                   ||--o{ refresh_tokens              : "owns"
    users                   ||--o{ email_verification_tokens   : "owns"
    users                   ||--o{ reviews                     : "writes"
    users                   ||--o{ comments                    : "writes"
    users                   ||--o{ wishlist                    : "saves"
    users                   ||--o{ review_reactions            : "reacts"
    users                   ||--o{ comment_reactions           : "reacts"
    users                   ||--o{ posts                       : "writes"
    users                   ||--o{ error_reports               : "reports"
    users                   ||--o| system_maintenance          : "updates"

    colleges                ||--o{ departments                 : "contains"
    colleges                ||--o{ course_colleges             : "tagged on"
    departments             ||--o{ course_departments          : "tagged on"
    teachers                ||--o{ course_teachers             : "teaches"

    courses                 ||--o{ course_teachers             : "has"
    courses                 ||--o{ course_departments          : "belongs to"
    courses                 ||--o{ course_colleges             : "belongs to"
    courses                 ||--o{ course_times                : "scheduled at"
    courses                 ||--o{ reviews                     : "receives"
    courses                 ||--o{ comments                    : "receives"
    courses                 ||--o{ wishlist                    : "saved by"

    reviews                 ||--o{ review_reactions            : "receives"
    reviews                 ||--o{ review_moderation_jobs      : "moderated by"
    reviews                 ||--o{ review_moderation_actions   : "audited by"
    reviews                 ||--o{ credit_adjustment_suggestions : "may trigger"
    review_moderation_jobs  |o--o{ review_moderation_actions   : "referenced by"
    review_moderation_jobs  |o--o{ credit_adjustment_suggestions : "referenced by"
    users                   ||--o{ credit_adjustment_suggestions : "subject of"
    users                   ||--o{ point_ledger_entries        : "earns"
    reviews                 |o--o{ point_ledger_entries        : "rewarded by"
    point_ledger_entries    |o--o| point_ledger_entries        : "reverses"
    users                   ||--o{ shop_purchases              : "buys"
    point_ledger_entries    ||--o| shop_purchases              : "pays for"
users                   ||--o{ credit_ledger_entries       : "scored by"
credit_adjustment_suggestions |o--o{ credit_ledger_entries : "applied as"
credit_ledger_entries   |o--o| credit_ledger_entries       : "reverses"
    comments                ||--o{ comment_reactions           : "receives"
    comments                |o--o{ comments                    : "replies to (parent_id)"
    course_sync_snapshots   |o--o{ course_sync_runs            : "applied by"
```

---

## Table Notes

### `reviews` display title

`reviews.semester` stores the student's course term. The API derives each review's
display title as `[semester] courses.title`; it is not stored on the review. A
course rename therefore updates the displayed name for existing reviews.

### Review moderation tables

Design rules live in `docs/ai_review_trust_design.md`. `reviews.moderation_status` is one of
`pending`, `accepted`, `collapsed`, `needs_review`, `not_required` (a `CHECK`, not a PostgreSQL
enum). `reviews.version` starts at 1 and increases on every edit; `moderated_version` records
which version the current non-pending status was decided for, so a result for an older version
never counts as a decision for the current one. `moderation_reasons` holds the reason codes of
the current disposition. Migration v39 backfilled existing reviews: non-blank `content` →
`pending` (no job created), blank or NULL `content` → `not_required` with
`moderated_version = version`.

Course rating averages and `review_count` cover non-deleted reviews whose `moderation_status`
is not `collapsed`; collapsed reviews are still listed but do not count. Summary input is
limited to `accepted` reviews with `moderated_version = version`.

`review_moderation_jobs` is the source of truth for AI moderation runs; Redis only carries the
job id. One job exists per review version: `idempotency_key` is `review:<review_id>:v<version>`
and is unique. `status` is `pending | running | succeeded | failed | superseded`; `outcome` is
`accepted | collapsed | needs_review`. `error_code` stores a stable code only, never provider
text or review text. `enqueued_at IS NULL` on a `pending` row means it still needs enqueueing.

`review_moderation_actions` is the audit trail of manual decisions (`from_status` →
`to_status`, optional `note`). `credit_adjustment_suggestions` holds proposed account-credit
penalties (`suggested | confirmed | rejected | revoked`); a suggestion has no effect until a
human confirms it. The partial unique index `uq_credit_suggestions_review_active` allows at
most one `suggested` or `confirmed` row per review, so a review can never carry two penalties.
Confirming a suggestion writes a `penalty` row to `credit_ledger_entries`; revoking a confirmed
one writes its reversal.

### `point_ledger_entries` Table

Append-only points ledger (rules in `docs/ai_review_trust_design.md`). A user's balance is the sum
of `amount` and may be negative. `reason_code` is `review_base | review_specific | first_writer |
shop_purchase`. A review grant has a positive `amount` and NULL `reverses_entry_id` /
`revoke_source`; a revocation is a new row with the negated amount, `reverses_entry_id` pointing at
the grant, and `revoke_source` `system` or `admin`. A `shop_purchase` row is a negative debit with
NULL `reverses_entry_id` and is never reversed (migration v42). Rows are never updated; the unique `reverses_entry_id` index lets a grant be reversed at
most once. A grant is live when no row reverses it. Granting a review's points takes the review row
lock; granting `first_writer` also takes a transaction advisory lock on the course so a course has
at most one live `first_writer` grant.

### `credit_ledger_entries` Table

Append-only account credit ledger (rules in `docs/ai_review_trust_design.md`, migration v43). Each
row records the `requested_delta`, the `applied_delta` after clamping to `0..credit_score_max`, and
the resulting `score_after`. A user's current score is the `score_after` of their highest `id`, or
`credit_score_initial` when they have no rows. `reason_code` is `penalty` (from a confirmed
`credit_adjustment_suggestions` row, `suggestion_id` set) or `admin_adjustment` (manual, `note`
required). A reversal is a new row with the same `reason_code`, `reverses_entry_id` pointing at the
cancelled row, the negated `applied_delta` as its request, and a required `note`. Rows are never
updated. Unique indexes allow one reversal per row and one non-reversal `penalty` per suggestion.
Every write takes a row lock on the user's `users` row so changes apply to the latest score. The
migration replays existing confirmations and revocations in time order.

### `shop_purchases` Table

One row per points-shop purchase; `product_name` and `price` are snapshots of the code-defined
catalog at purchase time. `ledger_entry_id` is the matching `shop_purchase` debit. `(user_id,
request_id)` is unique so a resent purchase request is charged once. Purchases take a row lock on
the buyer's `users` row so concurrent purchases cannot spend the same balance.

### `system_maintenance` Table

Exactly one row (`id = 1`) stores the current policy. The migration inserts it in
`off` mode. `manual` is active immediately; `scheduled` is active only while
`starts_at <= now < ends_at` (UTC instants). A database check requires a valid
time window only in scheduled mode. `updated_by` and `updated_at` record the last
admin change; deleting an admin leaves the policy intact. No scheduler mutates
the row at start or end time: each API request computes whether it is active.


### Enums

| Enum | Values | Used By |
|------|--------|---------|
| `course_type_enum` | `REQUIRED`, `ELECTIVE` | `courses.course_type` |

Reaction values in `review_reactions.reaction` and `comment_reactions.reaction` are stored as `SMALLINT` where `1` = like and `-1` = dislike.

`error_reports.source` and `error_reports.status` are `VARCHAR` guarded by `CHECK` constraints rather than PostgreSQL enums, so new triage states need no type migration. `posts.board` follows the same pattern.

### Soft-Delete Pattern

`reviews` and `comments` use soft-delete:
- `is_deleted` — logical deletion flag
- `deleted_at` — timestamp of deletion
- `deleted_by_user_id` — who deleted it (nullable; `SET NULL` if the moderator is later deleted)

### Key Indexes

| Table | Index | Columns |
|-------|-------|---------|
| `users` | `idx_users_email` | `email` (unique) |
| `courses` | `uq_courses_class_no_teacher_key` | `class_no`, `teacher_key` (unique) |
| `courses` | `idx_courses_subject_code` | `subject_code` |
| `reviews` | `idx_reviews_course_id_is_deleted` | `course_id`, `is_deleted` |
| `review_moderation_jobs` | `uq_review_moderation_jobs_idempotency_key` | `idempotency_key` (unique) |
| `review_moderation_jobs` | `idx_review_moderation_jobs_review_id` | `review_id` |
| `review_moderation_jobs` | `idx_review_moderation_jobs_status` | `status`, `next_attempt_at` |
| `review_moderation_actions` | `idx_review_moderation_actions_review_id` | `review_id` |
| `credit_adjustment_suggestions` | `uq_credit_suggestions_review_active` | `review_id` (unique, partial: `status IN ('suggested', 'confirmed')`) |
| `credit_adjustment_suggestions` | `idx_credit_suggestions_user_id` | `user_id` |
| `point_ledger_entries` | `uq_point_ledger_entries_reverses` | `reverses_entry_id` (unique) |
| `point_ledger_entries` | `idx_point_ledger_entries_user_id` | `user_id`, `created_at` |
| `point_ledger_entries` | `idx_point_ledger_entries_review_id` | `review_id` |
| `point_ledger_entries` | `idx_point_ledger_entries_course_reason` | `course_id`, `reason_code` |
| `credit_ledger_entries` | `uq_credit_ledger_entries_reverses` | `reverses_entry_id` (unique) |
| `credit_ledger_entries` | `uq_credit_ledger_entries_suggestion_penalty` | `suggestion_id` (unique, `WHERE reverses_entry_id IS NULL`) |
| `credit_ledger_entries` | `idx_credit_ledger_entries_user_id` | `user_id`, `id` |
| `shop_purchases` | `uq_shop_purchases_user_request` | `user_id`, `request_id` (unique) |
| `shop_purchases` | `idx_shop_purchases_user_created` | `user_id`, `created_at` |
| `comments` | `idx_comments_course_id_is_deleted` | `course_id`, `is_deleted` |
| `refresh_tokens` | `idx_refresh_tokens_token_hash` | `token_hash` (unique) |
| `course_times` | `idx_course_times_lookup` | `day`, `period` |
| `comment_reactions` | `idx_comment_reactions_comment_id` | `comment_id` |
| `review_reactions` | `idx_review_reactions_review_id` | `review_id` |
| `error_reports` | `idx_error_reports_created_at` | `created_at DESC` |
| `error_reports` | `idx_error_reports_status` | `status` |
| `error_reports` | `idx_error_reports_error_id` | `error_id` |
| `posts` | `idx_posts_created_id` | `created_at`, `id` |
| `posts` | `idx_posts_board_created_id` | `board`, `created_at`, `id` |
| `course_sync_runs` | `uq_course_sync_runs_job_id` | `job_id` (unique) |
| `course_sync_runs` | `idx_course_sync_runs_started_at` | `started_at DESC` |
| `course_sync_runs` | `idx_course_sync_runs_snapshot_id` | `snapshot_id` |
| `course_sync_snapshots` | `uq_course_sync_snapshots_content_sha256` | `content_sha256` (unique) |

### `courses` Table

A course is identified by `(class_no, teacher_key)`: the same class number taught by a
different set of teachers is a different course, with its own reviews and comments.
`teacher_key` is the course's teacher names trimmed, deduplicated, sorted and
joined with `|`, and must always agree with `course_teachers`.

Every non-key column holds the value from the **most recent** snapshot — a sync updates the
existing row rather than recording history, and `course_times` / `course_departments` /
`course_colleges` are replaced wholesale rather than merged. `last_semester` is the only
trace of when the course last ran; `latest_external_id` is the source `serialNo` kept for
traceability and identifies nothing, since the registry reuses it across semesters for
unrelated courses.

`syllabus_objectives` / `syllabus_content` / `syllabus_grading` come from the `syllabus`
object added in snapshot format 3.0.0. They are nullable throughout: older snapshots carry
no syllabus at all, and 79 of the 2266 courses in 115-1 leave it null. A snapshot without
the field blanks them, following the same latest-snapshot-wins rule as every other column.

See ADR 0002 for the full rationale.

### `metadata` Table

Singleton table enforced by `CHECK (id = 1)`.  
Tracks the current course-data version and the timestamp of the last sync from the upstream course registry.

### `course_sync_runs` Table

One row per course-sync attempt, written by the `app.cli.course_sync` CLI that the host
timer runs (ADR 0003) and listed on the admin console's course-sync tab. `stage` says where
the attempt stopped: `fetch` rows record a failure of ncu-course-fetcher itself, before any
snapshot existed; `import` rows cover everything after the file was read.

`status` is one of `running`, `succeeded`, `unchanged`, `failed` or `rejected`.
`unchanged` is a success that wrote nothing because the snapshot matched the one last
applied. `rejected` means the payload was refused before any write (a snapshot older than
the stored `last_semester`), recorded so a working guard is distinguishable from a sync
that never ran. `affected` holds the rows written per table. `notified_at` is set once the
failure alert was sent. `job_id` is only present on runs from the retired HTTP/arq path.

### `course_sync_snapshots` Table

The archive of every distinct snapshot received, kept indefinitely. `content_sha256` hashes
the canonical `data` object only — `meta.updatedAt` changes on every fetch, so including it
would store an identical copy each day. `payload` is the whole file as received. Rows are
never deleted while a run references them (`RESTRICT`).

### `posts` Table

Forum posts, one row per article. `board` is constrained to the four fixed boards, and the
composite indexes match the newest-first listing with and without a board filter.

`is_demo` marks the seeded example articles from migration v25; they have no `user_id` and the
API renders their author as「範例文章」. A post whose author is deleted keeps the row and reads
as「已刪除的使用者」.

### `error_reports` Table

Holds both halves of the error-reporting flow and is read by `/admin-console`:

- `source = 'server'` — written automatically by the backend unhandled-exception handler.
- `source = 'user'` — submitted from the in-app「傳送錯誤資訊」dialog, with the optional
  `user_description` the reporter typed.

`error_id` is the correlation id. A backend 500 generates it, returns it to the browser, and a
user report raised from that same failure carries it back, so both rows group under one id.
`user_id` is nullable because unauthenticated visitors can still report.

### `posts` Table

Forum articles are stored in PostgreSQL. The six boards are `課業討論`, `考古專區`,
`心情抒發`, `瞎聊`, `求職`, and `留學`, enforced by `ck_posts_board`.

| Column | Type | Rules |
|--------|------|-------|
| `id` | integer | Generated primary key |
| `board` | varchar(32) | Required; one of the six boards |
| `title` | varchar(120) | Required; trimmed length 1–120 |
| `content` | text | Required; trimmed length 1–10,000; rendered as plain text |
| `user_id` | UUID | Nullable FK to users; `SET NULL` on deletion |
| `is_demo` | boolean | Defaults to false; only seeded examples set this to true |
| `created_at` | timestamptz | Required; defaults to database time |

Indexes `idx_posts_created_id(created_at, id)` and
`idx_posts_board_created_id(board, created_at, id)` support newest-first lists.
Migration v25 adds four labeled example posts without creating fake user accounts.
The create API accepts only board, title, and content and derives authorship from
the authenticated user. Public reading exposes display names, never email addresses.

### `post_comments` and `post_comment_reactions` Tables

Article comments use the same visible behavior as course comments but are stored
separately. `post_comments.post_id` references `posts.id`; `parent_id` references
another comment in the same article (checked by the service). Content is trimmed,
required, and limited to 2,000 characters. `likes` and `dislikes` are non-negative.
Deleting a comment sets `is_deleted` and `deleted_at`, preserving its position and
replies while hiding its content, author, and vote counts from the API response.

`post_comment_reactions` has one row per `(user_id, comment_id)` and accepts only
`1` (like) or `-1` (dislike). Repeating the same reaction removes it; switching
reactions updates both counts. Lists are ordered by `(created_at, id)` before the
client applies the same tree and sort controls used for course comments.

Indexes `idx_post_comments_post_created`, `idx_post_comments_parent_id`,
`idx_post_comments_user_id`, and `idx_post_comment_reactions_comment_id` cover
listing, threading, ownership, and vote lookup.

### Cascade Rules

| Relationship | On Delete |
|--------------|-----------|
| `courses` → child tables (`reviews`, `comments`, `course_teachers`, …) | `CASCADE` |
| `users` → `reviews.user_id` | `SET NULL` (review is preserved, author anonymised) |
| `users` → `comments.user_id` | `SET NULL` |
| `reviews` → `review_moderation_jobs`, `review_moderation_actions`, `credit_adjustment_suggestions` | `CASCADE` |
| `review_moderation_jobs` → `review_moderation_actions.job_id`, `credit_adjustment_suggestions.job_id` | `SET NULL` |
| `users` → `credit_adjustment_suggestions.user_id` | `CASCADE` |
| `users` → `point_ledger_entries.user_id` | `CASCADE`; `created_by_user_id` → `SET NULL` |
| `users` → `shop_purchases.user_id` | `CASCADE` |
| `users` → `credit_ledger_entries.user_id` | `CASCADE`; `created_by_user_id` → `SET NULL` |
| `credit_adjustment_suggestions` → `credit_ledger_entries.suggestion_id` | `SET NULL` (ledger rows are kept) |
| `reviews`, `courses` → `point_ledger_entries.review_id` / `course_id` | `SET NULL` (ledger rows are kept) |
| `users` → `review_moderation_actions.actor_user_id`, `credit_adjustment_suggestions.decided_by_user_id` / `revoked_by_user_id` | `SET NULL` |
| `users` → `posts.user_id` | `SET NULL` (article is preserved) |
| `posts` → `post_comments` | `CASCADE` |
| `post_comments` → `post_comment_reactions` | `CASCADE` |
| `users` → `post_comments.user_id` | `SET NULL` (comment is preserved) |
| `users` → `post_comment_reactions.user_id` | `CASCADE` |
| `users` → `error_reports.user_id` | `SET NULL` (report is preserved, reporter anonymised) |
| `users` → `posts.user_id` | `SET NULL` (post is preserved, author anonymised) |
| `users` → `refresh_tokens`, `email_verification_tokens`, `wishlist` | `CASCADE` |
| `colleges` → `departments` | `CASCADE` |
