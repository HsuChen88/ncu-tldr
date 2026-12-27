"""Add review versioning, moderation status, and the moderation job/audit/credit tables."""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "d3a8f15b7c92"
down_revision = "b2e9c47d1f68"
branch_labels = None
depends_on = None

REVIEW_STATUSES = "'pending', 'accepted', 'collapsed', 'needs_review', 'not_required'"


def upgrade() -> None:
    # Constant defaults: PostgreSQL adds these columns without rewriting the table.
    op.add_column("reviews", sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False))
    op.add_column(
        "reviews",
        sa.Column("moderation_status", sa.Text(), server_default=sa.text("'not_required'"), nullable=False),
    )
    op.add_column("reviews", sa.Column("moderation_reasons", postgresql.JSONB(), nullable=True))
    op.add_column("reviews", sa.Column("moderated_version", sa.Integer(), nullable=True))
    op.add_column("reviews", sa.Column("moderated_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        "reviews",
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_check_constraint("ck_reviews_moderation_status", "reviews", f"moderation_status IN ({REVIEW_STATUSES})")

    # Backfill. Existing text reviews become 'pending' without a job (a later backfill can
    # enqueue them); rating-only reviews need no moderation. updated_at starts at created_at.
    op.execute("UPDATE reviews SET updated_at = created_at")
    op.execute("UPDATE reviews SET moderation_status = 'pending' WHERE content IS NOT NULL AND btrim(content) <> ''")
    op.execute(
        "UPDATE reviews SET moderation_status = 'not_required', moderated_version = version, moderated_at = now() "
        "WHERE content IS NULL OR btrim(content) = ''"
    )

    op.create_table(
        "review_moderation_jobs",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), primary_key=True),
        sa.Column("review_id", sa.Integer(), sa.ForeignKey("reviews.id", ondelete="CASCADE"), nullable=False),
        sa.Column("review_version", sa.Integer(), nullable=False),
        sa.Column("status", sa.Text(), server_default=sa.text("'pending'"), nullable=False),
        sa.Column("attempts", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("max_attempts", sa.Integer(), server_default=sa.text("3"), nullable=False),
        sa.Column("idempotency_key", sa.Text(), nullable=False),
        sa.Column("input_hash", sa.Text(), nullable=True),
        sa.Column("model_version", sa.Text(), nullable=True),
        sa.Column("question_set_version", sa.Text(), nullable=True),
        sa.Column("rule_version", sa.Text(), nullable=True),
        sa.Column("judgments", postgresql.JSONB(), nullable=True),
        sa.Column("outcome", sa.Text(), nullable=True),
        sa.Column("reasons", postgresql.JSONB(), nullable=True),
        sa.Column("error_code", sa.Text(), nullable=True),
        sa.Column("prompt_tokens", sa.Integer(), nullable=True),
        sa.Column("completion_tokens", sa.Integer(), nullable=True),
        sa.Column("estimated_cost_usd", sa.Numeric(12, 6), nullable=True),
        sa.Column("duration_ms", sa.Integer(), nullable=True),
        sa.Column("enqueued_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("next_attempt_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint("idempotency_key", name="uq_review_moderation_jobs_idempotency_key"),
        sa.CheckConstraint(
            "status IN ('pending', 'running', 'succeeded', 'failed', 'superseded')",
            name="ck_review_moderation_jobs_status",
        ),
        sa.CheckConstraint(
            "outcome IS NULL OR outcome IN ('accepted', 'collapsed', 'needs_review')",
            name="ck_review_moderation_jobs_outcome",
        ),
    )
    op.create_index("idx_review_moderation_jobs_review_id", "review_moderation_jobs", ["review_id"])
    op.create_index("idx_review_moderation_jobs_status", "review_moderation_jobs", ["status", "next_attempt_at"])

    op.create_table(
        "review_moderation_actions",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), primary_key=True),
        sa.Column("review_id", sa.Integer(), sa.ForeignKey("reviews.id", ondelete="CASCADE"), nullable=False),
        sa.Column("review_version", sa.Integer(), nullable=False),
        sa.Column("job_id", sa.BigInteger(), sa.ForeignKey("review_moderation_jobs.id", ondelete="SET NULL"), nullable=True),
        sa.Column("actor_user_id", sa.UUID(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("from_status", sa.Text(), nullable=False),
        sa.Column("to_status", sa.Text(), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("idx_review_moderation_actions_review_id", "review_moderation_actions", ["review_id"])

    op.create_table(
        "credit_adjustment_suggestions",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), primary_key=True),
        sa.Column("user_id", sa.UUID(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("review_id", sa.Integer(), sa.ForeignKey("reviews.id", ondelete="CASCADE"), nullable=False),
        sa.Column("review_version", sa.Integer(), nullable=False),
        sa.Column("job_id", sa.BigInteger(), sa.ForeignKey("review_moderation_jobs.id", ondelete="SET NULL"), nullable=True),
        sa.Column("reason_codes", postgresql.JSONB(), nullable=False),
        sa.Column("status", sa.Text(), server_default=sa.text("'suggested'"), nullable=False),
        sa.Column("decided_by_user_id", sa.UUID(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("decision_note", sa.Text(), nullable=True),
        sa.Column("revoked_by_user_id", sa.UUID(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoke_reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "status IN ('suggested', 'confirmed', 'rejected', 'revoked')",
            name="ck_credit_adjustment_suggestions_status",
        ),
    )
    # One review can never carry two live suggestions, hence never two penalties.
    op.create_index(
        "uq_credit_suggestions_review_active",
        "credit_adjustment_suggestions",
        ["review_id"],
        unique=True,
        postgresql_where=sa.text("status IN ('suggested', 'confirmed')"),
    )
    op.create_index("idx_credit_suggestions_user_id", "credit_adjustment_suggestions", ["user_id"])


def downgrade() -> None:
    op.drop_table("credit_adjustment_suggestions")
    op.drop_table("review_moderation_actions")
    op.drop_table("review_moderation_jobs")
    op.drop_constraint("ck_reviews_moderation_status", "reviews", type_="check")
    for column in ("updated_at", "moderated_at", "moderated_version", "moderation_reasons", "moderation_status", "version"):
        op.drop_column("reviews", column)
