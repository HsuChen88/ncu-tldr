"""Add the append-only account credit ledger and backfill it from settled credit suggestions."""

from collections import defaultdict

import sqlalchemy as sa

from alembic import op

revision = "b8d2e5f1a6c4"
down_revision = "f3a7d2c9b8e1"
branch_labels = None
depends_on = None

# Values in force when the score was derived from suggestion states (before this migration).
_INITIAL, _MAX, _PENALTY = 100, 100, 20


def upgrade() -> None:
    op.create_table(
        "credit_ledger_entries",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), primary_key=True),
        sa.Column("user_id", sa.UUID(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("reason_code", sa.Text(), nullable=False),
        sa.Column("requested_delta", sa.Integer(), nullable=False),
        sa.Column("applied_delta", sa.Integer(), nullable=False),
        sa.Column("score_after", sa.Integer(), nullable=False),
        sa.Column(
            "suggestion_id",
            sa.BigInteger(),
            sa.ForeignKey("credit_adjustment_suggestions.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("reverses_entry_id", sa.BigInteger(), sa.ForeignKey("credit_ledger_entries.id"), nullable=True),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("created_by_user_id", sa.UUID(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("reason_code IN ('penalty', 'admin_adjustment')", name="ck_credit_ledger_entries_reason_code"),
        sa.CheckConstraint("score_after >= 0", name="ck_credit_ledger_entries_score_nonnegative"),
        sa.CheckConstraint(
            "reverses_entry_id IS NOT NULL OR requested_delta <> 0", name="ck_credit_ledger_entries_requested_nonzero"
        ),
        sa.CheckConstraint(
            "(reason_code <> 'admin_adjustment' AND reverses_entry_id IS NULL) OR note IS NOT NULL",
            name="ck_credit_ledger_entries_note_required",
        ),
    )
    op.create_index("uq_credit_ledger_entries_reverses", "credit_ledger_entries", ["reverses_entry_id"], unique=True)
    op.create_index(
        "uq_credit_ledger_entries_suggestion_penalty",
        "credit_ledger_entries",
        ["suggestion_id"],
        unique=True,
        postgresql_where=sa.text("reverses_entry_id IS NULL"),
    )
    op.create_index("idx_credit_ledger_entries_user_id", "credit_ledger_entries", ["user_id", "id"])
    _backfill()


def _backfill() -> None:
    """Replay every confirmation and revocation in time order under the clamping rule.

    Scores match the old derived value except for a user whose penalties hit 0 before one was
    revoked: the old value clamped only at the end, the replay gives back what that penalty took.
    """
    bind = op.get_bind()
    rows = bind.execute(
        sa.text(
            "SELECT id, user_id, status, decided_by_user_id, decided_at, decision_note,"
            " revoked_by_user_id, revoked_at, revoke_reason"
            " FROM credit_adjustment_suggestions"
            " WHERE status IN ('confirmed', 'revoked') AND decided_at IS NOT NULL"
        )
    ).all()
    events: dict = defaultdict(list)
    for r in rows:
        events[r.user_id].append((r.decided_at, 0, r.id, "confirm", r.decided_by_user_id, r.decision_note))
        if r.status == "revoked" and r.revoked_at is not None:
            events[r.user_id].append((r.revoked_at, 1, r.id, "revoke", r.revoked_by_user_id, r.revoke_reason or "revoked"))
    insert = sa.text(
        "INSERT INTO credit_ledger_entries (user_id, reason_code, requested_delta, applied_delta, score_after,"
        " suggestion_id, reverses_entry_id, note, created_by_user_id, created_at)"
        " VALUES (:user_id, 'penalty', :requested, :applied, :after, :suggestion_id, :reverses, :note, :actor, :at)"
        " RETURNING id"
    )
    for user_id, user_events in events.items():
        score = _INITIAL
        penalties: dict[int, tuple[int, int]] = {}
        for at, _, suggestion_id, kind, actor, note in sorted(user_events):
            if kind == "confirm":
                requested, reverses = -_PENALTY, None
            else:
                entry_id, applied = penalties[suggestion_id]
                requested, reverses = -applied, entry_id
            after = max(0, min(_MAX, score + requested))
            params = {
                "user_id": user_id,
                "requested": requested,
                "applied": after - score,
                "after": after,
                "suggestion_id": suggestion_id,
                "reverses": reverses,
                "note": note,
                "actor": actor,
                "at": at,
            }
            entry_id = bind.execute(insert, params).scalar_one()
            if kind == "confirm":
                penalties[suggestion_id] = (entry_id, after - score)
            score = after


def downgrade() -> None:
    op.drop_table("credit_ledger_entries")
