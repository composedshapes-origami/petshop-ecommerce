"""One shop page, /belanja (D48).

The storefront had three ways into the same catalog: Belanja (/shop), Anjing (/anjing)
and Kucing (/kucing). Now there's one Belanja page that sells dog, cat and "both"
products, with the pet as a filter (`?jenis=dog|cat`). The old URLs answer 301.

- Header menu: "Belanja" keeps /belanja and loses its Anjing/Kucing children.
- Footer menu: the Anjing/Kucing links point at the filtered shop instead.

Only rows that still hold the seeded URLs change, so staff edits made in A13 stay.

Revision ID: 0028
Revises: 0027
Create Date: 2026-11-30
"""

import uuid
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0028"
down_revision: str | None = "0027"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

FOOTER = {"/anjing": "/belanja?jenis=dog", "/kucing": "/belanja?jenis=cat"}

UPGRADE: list[tuple[str, dict[str, str]]] = [
    ("DELETE FROM menu_nodes WHERE menu_key = 'header' AND url IN ('/anjing', '/kucing')", {}),
    # A header parent with no children left is a plain link again.
    (
        "UPDATE menu_nodes p SET is_parent = false, updated_at = now() "
        "WHERE p.menu_key = 'header' AND p.is_parent AND p.url IS NOT NULL "
        "AND NOT EXISTS (SELECT 1 FROM menu_nodes c WHERE c.parent_id = p.id)",
        {},
    ),
    (
        "UPDATE menu_nodes SET url = '/belanja', updated_at = now() "
        "WHERE menu_key = 'header' AND url = '/shop'",
        {},
    ),
    *(
        (
            "UPDATE menu_nodes SET url = :new, updated_at = now() "
            "WHERE menu_key = 'footer' AND url = :old",
            {"old": old, "new": new},
        )
        for old, new in FOOTER.items()
    ),
]
"""Plain statements, so the test seed (tests/factories.py) runs exactly these."""


def upgrade() -> None:
    conn = op.get_bind()
    for sql, params in UPGRADE:
        conn.execute(sa.text(sql).bindparams(**params))


def downgrade() -> None:
    conn = op.get_bind()
    for old, new in FOOTER.items():
        conn.execute(
            sa.text(
                "UPDATE menu_nodes SET url = :old, updated_at = now() "
                "WHERE menu_key = 'footer' AND url = :new"
            ).bindparams(old=old, new=new)
        )
    parent = conn.execute(
        sa.text(
            "SELECT id FROM menu_nodes WHERE menu_key = 'header' AND parent_id IS NULL "
            "AND url = '/belanja' ORDER BY position LIMIT 1"
        )
    ).scalar()
    if parent is None:
        return
    conn.execute(
        sa.text("UPDATE menu_nodes SET is_parent = true WHERE id = :id").bindparams(id=parent)
    )
    for position, (text, url) in enumerate((("Anjing", "/anjing"), ("Kucing", "/kucing"))):
        conn.execute(
            sa.text(
                "INSERT INTO menu_nodes (id, menu_key, parent_id, position, text, url, "
                "is_parent) VALUES (:id, 'header', :p, :pos, :t, :u, false)"
            ).bindparams(id=uuid.uuid7(), p=parent, pos=position, t=text, u=url)
        )
