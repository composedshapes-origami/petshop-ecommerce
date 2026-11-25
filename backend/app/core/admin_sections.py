"""Admin sections and their permission keys (A1-A17, D26).

The admin menu's node URLs map to these keys: `/admin` → `dashboard`,
`/admin/orders/…` → `orders`. A node whose URL maps to no key is refused.
"""

from typing import Final

# key → label (Bahasa Indonesia)
RBAC_SECTIONS: Final[dict[str, str]] = {
    "dashboard": "Dasbor",
    "products": "Produk",
    "categories": "Kategori",
    "inventory": "Stok",
    "orders": "Pesanan",
    "payments": "Pembayaran",
    "customers": "Pelanggan",
    "vouchers": "Voucher & Diskon",
    "reports": "Laporan",
    "content": "Konten",
    "menus": "Menu",
    "branding": "Tampilan Toko",
    "marketplace": "Marketplace",
}

# Hard-coded SUPERADMIN checks, never RBAC grants (D25, D26, D27).
SUPERADMIN_SECTIONS: Final[dict[str, str]] = {
    "users": "Staf",
    "roles": "Peran & Izin",
    "activity": "Log Aktivitas",
    "settings": "Retensi Data",
}

# Every active staff member, for their own settings only. Not in the RBAC matrix (A23).
SELF_SECTIONS: Final[dict[str, str]] = {
    "notifikasi": "Notifikasi",
}

ALL_SECTIONS: Final[dict[str, str]] = {**RBAC_SECTIONS, **SUPERADMIN_SECTIONS, **SELF_SECTIONS}


def section_for_url(url: str | None) -> str | None:
    """`/admin/reports/sales` → `reports`. None for non-admin or unknown URLs."""
    if not url:
        return None
    path = url.split("?", 1)[0].split("#", 1)[0].rstrip("/")
    if path == "/admin":
        return "dashboard"
    parts = path.split("/")
    if len(parts) < 3 or parts[0] != "" or parts[1] != "admin":
        return None
    key = parts[2]
    return key if key in ALL_SECTIONS else None
