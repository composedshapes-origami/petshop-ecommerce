"""Store branding: brand_versions, seeded with the theme.css defaults (A17, D31).

Revision ID: 0003
Revises: 0002
Create Date: 2026-11-04
"""

import json
import uuid
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TZ = sa.DateTime(timezone=True)

# A frozen copy of BrandData() at the time of writing. Migrations never import app code.
SEED = {
    "store_name": "Petshop",
    "tagline": "Camilan dan perlengkapan terbaik untuk anjing dan kucing Anda.",
    "legal_name": "",
    "colors": {
        "navy_950": "#061f33",
        "navy_900": "#0a2e4a",
        "navy_700": "#1d4a6e",
        "sun_400": "#ffd100",
        "sun_500": "#f2c200",
        "aqua_100": "#d4f5f7",
        "aqua_300": "#9be6ee",
        "card": "#eef5fd",
        "lavender": "#ede3fb",
        "sage": "#e5eed3",
        "ink": "#0a2e4a",
        "muted": "#4b6378",
    },
    "font_display": "fredoka",
    "font_body": "jost",
    "radius": "medium",
}


def upgrade() -> None:
    op.create_table(
        "brand_versions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("data", JSONB(), nullable=False),
        sa.Column("created_by", sa.Uuid(), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("published_by", sa.Uuid(), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("published_at", TZ),
        sa.Column("created_at", TZ, server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", TZ, server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint(
            "status IN ('draft', 'published', 'archived')", name="ck_brand_versions_status"
        ),
    )
    op.create_index(
        "ux_brand_versions_one_published",
        "brand_versions",
        ["status"],
        unique=True,
        postgresql_where=sa.text("status = 'published'"),
    )
    op.create_index(
        "ux_brand_versions_one_draft",
        "brand_versions",
        ["status"],
        unique=True,
        postgresql_where=sa.text("status = 'draft'"),
    )
    op.create_index(
        "ix_brand_versions_status_published_at", "brand_versions", ["status", "published_at"]
    )
    op.execute(
        sa.text(
            "INSERT INTO brand_versions (id, status, data, published_at) "
            "VALUES (:id, 'published', CAST(:data AS jsonb), now())"
        ).bindparams(id=uuid.uuid7(), data=json.dumps(SEED))
    )


def downgrade() -> None:
    op.drop_table("brand_versions")
