"""Admin menu icons → usednd-menu registry names (D19).

0004 seeded a few icon keys the library's registry doesn't have, so they
rendered blank and the Menu Builder's picker couldn't select them.

Revision ID: 0010
Revises: 0009
Create Date: 2026-11-04
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0010"
down_revision: str | None = "0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

RENAMES = {
    "receipt": "cart",
    "credit-card": "card",
    "ticket": "tag",
    "chart": "chart-bar",
    "file-text": "file",
    "palette": "image",
}


def upgrade() -> None:
    for old, new in RENAMES.items():
        op.execute(
            sa.text(
                "UPDATE menu_nodes SET icon = :new WHERE menu_key = 'admin' AND icon = :old"
            ).bindparams(old=old, new=new)
        )


def downgrade() -> None:
    for old, new in RENAMES.items():
        op.execute(
            sa.text(
                "UPDATE menu_nodes SET icon = :old WHERE menu_key = 'admin' AND icon = :new"
            ).bindparams(old=old, new=new)
        )
