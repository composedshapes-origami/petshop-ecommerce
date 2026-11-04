"""RBAC: menus, permissions, role grants, staff status, activity log (A13-A16, D25-D27).

- `admin_activity_log` is a TimescaleDB hypertable, compressed after 30 days,
  dropped after 18 months (D27).
- Seeds the 6 permissions and default header, footer and admin menus.

Revision ID: 0004
Revises: 0003
Create Date: 2026-11-04
"""

import uuid
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TZ = sa.DateTime(timezone=True)

PERMISSIONS = [
    ("list", "List", 1),
    ("view", "View Details", 2),
    ("create", "Create New", 3),
    ("update", "Update", 4),
    ("delete", "Delete", 5),
    ("export", "Export", 6),
]

# (text, url, icon, children). Frozen copy; the Menu Builder edits it afterwards.
ADMIN_MENU = [
    ("Dasbor", "/admin", "home", None),
    (
        "Katalog",
        None,
        "package",
        [
            ("Produk", "/admin/products", None, None),
            ("Kategori", "/admin/categories", None, None),
            ("Stok", "/admin/inventory", None, None),
        ],
    ),
    ("Pesanan", "/admin/orders", "receipt", None),
    ("Pembayaran", "/admin/payments", "credit-card", None),
    ("Pelanggan", "/admin/customers", "users", None),
    ("Voucher & Diskon", "/admin/vouchers", "ticket", None),
    (
        "Laporan",
        None,
        "chart",
        [
            ("Penjualan", "/admin/reports/sales", None, None),
            ("Produk Terlaris", "/admin/reports/best-sellers", None, None),
        ],
    ),
    (
        "Konten",
        None,
        "file-text",
        [
            ("Banner", "/admin/content/banners", None, None),
            ("Blog", "/admin/content/blog", None, None),
            ("FAQ", "/admin/content/faq", None, None),
            ("Halaman", "/admin/content/pages", None, None),
            ("Pengaturan Toko", "/admin/content/settings", None, None),
        ],
    ),
    (
        "Tampilan",
        None,
        "palette",
        [
            ("Tampilan Toko", "/admin/branding", None, None),
            ("Menu", "/admin/menus", None, None),
        ],
    ),
    (
        "Pengaturan Admin",
        None,
        "shield",
        [
            ("Staf", "/admin/users", None, None),
            ("Peran & Izin", "/admin/roles", None, None),
            ("Log Aktivitas", "/admin/activity", None, None),
        ],
    ),
]

HEADER_MENU = [
    ("Beranda", "/", None, None),
    ("Tentang Kami", "/tentang-kami", None, None),
    (
        "Belanja",
        "/belanja",
        None,
        [("Anjing", "/anjing", None, None), ("Kucing", "/kucing", None, None)],
    ),
    ("Blog", "/blog", None, None),
    ("Kontak", "/kontak", None, None),
]

FOOTER_MENU = [
    (
        "Belanja",
        None,
        None,
        [("Anjing", "/anjing", None, None), ("Kucing", "/kucing", None, None)],
    ),
    (
        "Informasi",
        None,
        None,
        [
            ("Tentang Kami", "/tentang-kami", None, None),
            ("Pengiriman & Retur", "/pengiriman-retur", None, None),
            ("FAQ", "/faq", None, None),
        ],
    ),
]


def _section(url: str | None) -> str | None:
    if url is None:
        return None
    if url == "/admin":
        return "dashboard"
    return url.split("/")[2]


def _seed(menu_key: str, items: list, parent: uuid.UUID | None = None) -> None:  # type: ignore[type-arg]
    for position, (text, url, icon, children) in enumerate(items):
        node_id = uuid.uuid7()
        op.execute(
            sa.text(
                "INSERT INTO menu_nodes (id, menu_key, parent_id, position, text, url, icon, "
                "is_parent, permission_key) VALUES (:id, :mk, :p, :pos, :t, :u, :i, :ip, :pk)"
            ).bindparams(
                id=node_id,
                mk=menu_key,
                p=parent,
                pos=position,
                t=text,
                u=url,
                i=icon,
                ip=children is not None,
                pk=_section(url) if menu_key == "admin" else None,
            )
        )
        if children is not None:
            _seed(menu_key, children, node_id)


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("staff_status", sa.String(16), nullable=False, server_default="none"),
    )
    op.create_index("ix_users_staff_status", "users", ["staff_status"])
    op.create_check_constraint(
        "ck_users_staff_status", "users", "staff_status IN ('none', 'active', 'suspended')"
    )
    op.add_column(
        "roles", sa.Column("description", sa.String(200), nullable=False, server_default="")
    )

    op.create_table(
        "menu_nodes",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("menu_key", sa.String(16), nullable=False),
        sa.Column("parent_id", sa.Uuid(), sa.ForeignKey("menu_nodes.id", ondelete="CASCADE")),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("text", sa.String(60), nullable=False),
        sa.Column("url", sa.String(300)),
        sa.Column("icon", sa.String(40)),
        sa.Column("is_parent", sa.Boolean(), nullable=False),
        sa.Column("permission_key", sa.String(40)),
        sa.Column("created_at", TZ, server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", TZ, server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint(
            "menu_key IN ('header', 'footer', 'admin')", name="ck_menu_nodes_menu_key"
        ),
    )
    op.create_index(
        "ix_menu_nodes_menu_key_parent_id_position",
        "menu_nodes",
        ["menu_key", "parent_id", "position"],
    )
    op.create_index("ix_menu_nodes_permission_key", "menu_nodes", ["permission_key"])

    op.create_table(
        "permissions",
        sa.Column("code", sa.String(16), primary_key=True),
        sa.Column("label", sa.String(40), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
    )
    op.create_table(
        "role_permissions",
        sa.Column(
            "role_id", sa.Uuid(), sa.ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True
        ),
        sa.Column(
            "menu_node_id",
            sa.Uuid(),
            sa.ForeignKey("menu_nodes.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "permission_code",
            sa.String(16),
            sa.ForeignKey("permissions.code", ondelete="CASCADE"),
            primary_key=True,
        ),
    )
    op.create_index("ix_role_permissions_menu_node_id", "role_permissions", ["menu_node_id"])

    op.create_table(
        "admin_activity_log",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("created_at", TZ, primary_key=True),
        sa.Column("user_id", sa.Uuid()),
        sa.Column("user_email", sa.String(320)),
        sa.Column("role_names", JSONB(), nullable=False),
        sa.Column("ip", sa.String(64)),
        sa.Column("user_agent", sa.String(300)),
        sa.Column("request_id", sa.String(64)),
        sa.Column("menu_key", sa.String(40)),
        sa.Column("action", sa.String(32), nullable=False),
        sa.Column("granted", sa.Boolean(), nullable=False),
        sa.Column("entity", sa.String(40)),
        sa.Column("entity_id", sa.String(64)),
        sa.Column("method", sa.String(8)),
        sa.Column("path", sa.String(300)),
        sa.Column("status_code", sa.Integer()),
        sa.Column("before", JSONB()),
        sa.Column("after", JSONB()),
        sa.Column("details", JSONB()),
    )
    op.create_index("ix_admin_activity_log_created_at", "admin_activity_log", ["created_at"])
    op.create_index(
        "ix_admin_activity_log_user_id_created_at", "admin_activity_log", ["user_id", "created_at"]
    )
    op.create_index(
        "ix_admin_activity_log_menu_key_created_at",
        "admin_activity_log",
        ["menu_key", "created_at"],
    )
    op.create_index(
        "ix_admin_activity_log_entity_entity_id", "admin_activity_log", ["entity", "entity_id"]
    )
    # D5, D27: time-series, compressed after 30 days, kept 18 months. Docker, CI and
    # production run TimescaleDB; a plain-Postgres dev database just keeps a normal table
    # (and /health reports "degraded").
    op.execute(
        """
        DO $$
        BEGIN
          IF EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'timescaledb') THEN
            PERFORM create_hypertable('admin_activity_log', by_range('created_at',
              INTERVAL '7 days'), create_default_indexes => false);
            ALTER TABLE admin_activity_log SET (timescaledb.compress,
              timescaledb.compress_segmentby = 'user_id',
              timescaledb.compress_orderby = 'created_at DESC');
            PERFORM add_compression_policy('admin_activity_log', INTERVAL '30 days');
            PERFORM add_retention_policy('admin_activity_log', INTERVAL '18 months');
          END IF;
        END $$;
        """
    )

    for code, label, position in PERMISSIONS:
        op.execute(
            sa.text(
                "INSERT INTO permissions (code, label, position) VALUES (:c, :l, :p)"
            ).bindparams(c=code, l=label, p=position)
        )
    _seed("admin", ADMIN_MENU)
    _seed("header", HEADER_MENU)
    _seed("footer", FOOTER_MENU)

    # Existing superadmins are active staff (D25).
    op.execute(
        "UPDATE users SET staff_status = 'active' WHERE id IN ("
        "SELECT ur.user_id FROM user_roles ur JOIN roles r ON r.id = ur.role_id "
        "WHERE r.name = 'superadmin')"
    )


def downgrade() -> None:
    op.execute(
        """
        DO $$
        BEGIN
          IF EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'timescaledb') THEN
            PERFORM remove_retention_policy('admin_activity_log', if_exists => true);
            PERFORM remove_compression_policy('admin_activity_log', if_exists => true);
          END IF;
        END $$;
        """
    )
    op.drop_table("admin_activity_log")
    op.drop_table("role_permissions")
    op.drop_table("permissions")
    op.drop_table("menu_nodes")
    op.drop_column("roles", "description")
    op.drop_constraint("ck_users_staff_status", "users", type_="check")
    op.drop_index("ix_users_staff_status", "users")
    op.drop_column("users", "staff_status")
