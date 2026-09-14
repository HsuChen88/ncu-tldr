"""Allow new code to omit the legacy review title during the expand phase."""

import sqlalchemy as sa
from alembic import op

revision = "b2d7c4e9f1a0"
down_revision = "f7a1b9d0c452"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column("reviews", "title", server_default=sa.text("''"))


def downgrade() -> None:
    op.alter_column("reviews", "title", server_default=None)
