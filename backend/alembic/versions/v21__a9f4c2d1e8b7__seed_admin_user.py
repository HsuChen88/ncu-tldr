"""seed admin user

Revision ID: a9f4c2d1e8b7
Revises: f1a2b3c4d5e6
Create Date: 2026-08-24

"""

from typing import Sequence, Union

from alembic import op
import bcrypt
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "a9f4c2d1e8b7"
down_revision: Union[str, Sequence[str], None] = "f1a2b3c4d5e6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_ADMIN_EMAIL = "100000000@cc.ncu.edu.tw"
_ADMIN_PASSWORD = "~Fuckyou1234"


def upgrade() -> None:
    """Initialize or refresh the management account in users."""
    bind = op.get_bind()
    hashed_password = bcrypt.hashpw(_ADMIN_PASSWORD.encode(), bcrypt.gensalt()).decode()

    bind.execute(
        sa.text(
            """
            INSERT INTO users (email, hashed_password, display_name, is_active, email_verified)
            VALUES (:email, :hashed_password, :display_name, true, true)
            ON CONFLICT (email) DO UPDATE
            SET hashed_password = EXCLUDED.hashed_password,
                display_name = EXCLUDED.display_name,
                is_active = true,
                email_verified = true
            """
        ),
        {
            "email": _ADMIN_EMAIL,
            "hashed_password": hashed_password,
            "display_name": "Admin",
        },
    )


def downgrade() -> None:
    """Remove the seeded management account."""
    bind = op.get_bind()
    bind.execute(sa.text("DELETE FROM users WHERE email = :email"), {"email": _ADMIN_EMAIL})
