"""Admin: Excel exports (A10, D24). Each needs `export` on its own section.

Every export takes the same filters as its list endpoint, so the file is
exactly what's on screen. Registered before the other admin routers so
`…/export.xlsx` never reaches a `/{id}` route.
"""

from typing import Annotated, Any

from fastapi import Depends, Query, Response

from app.api.v1.admin import admin_router
from app.api.v1.admin.activity import ActivityFilters
from app.api.v1.admin.customers import CustomerFilters
from app.api.v1.admin.inventory import InventoryFilters
from app.api.v1.admin.orders import OrderFilters
from app.api.v1.admin.payments import PaymentFilters
from app.api.v1.admin.products import ProductFilters, filters_of
from app.api.v1.admin.reports import BestParams, SalesParams
from app.core.audit import AuditDep
from app.core.db import SessionDep
from app.core.excel import MAX_ROWS, Col, build_xlsx, check_size, xlsx_response
from app.core.permissions import require_permission, require_superadmin
from app.models.auth import User
from app.models.marketplace import PLATFORM_LABELS
from app.schemas.common import PageParams
from app.schemas.marketplace import PlatformPrice, PricingParams, VariantPricing
from app.schemas.orders import PaymentRead
from app.services import activity as activity_service
from app.services import catalog, marketplace_pricing
from app.services import customers as customer_service
from app.services import orders as order_service
from app.services import payments as payment_service
from app.services import reports as report_service

router = admin_router("", "admin-exports")

_ONE = PageParams(page=1, page_size=1)
_XLSX_RESPONSE: dict[int | str, dict[str, Any]] = {
    200: {
        "content": {"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": {}},
        "description": "An .xlsx file",
    }
}


def _route(path: str, name: str, summary: str):
    return router.get(
        path,
        status_code=200,
        response_class=Response,
        responses=_XLSX_RESPONSE,
        summary=summary,
        name=name,
    )


def _log(audit: AuditDep, section: str, rows: int, filters: dict[str, Any]) -> None:
    audit.record("export", section, rows=rows, filters=filters)


# ---------------------------------------------------------------- A1 products (one row per variant)


@_route("/products/export.xlsx", "products", "Products and variants (.xlsx)")
async def products(
    session: SessionDep,
    _user: Annotated[User, Depends(require_permission("products", "export"))],
    audit: AuditDep,
    q: Annotated[ProductFilters, Query()],
) -> Response:
    _, total = await catalog.list_products(session, _ONE, **filters_of(q))  # type: ignore[arg-type]
    check_size(total)
    items, _ = await catalog.list_products(session, _ONE, limit=MAX_ROWS, **filters_of(q))  # type: ignore[arg-type]
    by_id = {p.id: p for p in items}
    variants, vtotal = await catalog.list_inventory(
        session,
        _ONE,
        q=None,
        low_stock=None,
        product_id=None,
        product_ids=list(by_id),
        limit=MAX_ROWS,
    )
    check_size(vtotal)
    variants.sort(key=lambda v: (items.index(by_id[v.product_id]), v.sku))
    cols = [
        Col("Produk", lambda v: v.product_name, width=32),
        Col("Varian", lambda v: v.variant_name, width=18),
        Col("SKU", lambda v: v.sku, width=18),
        Col("Kategori", lambda v: by_id[v.product_id].category_name, width=18),
        Col("Merek", lambda v: by_id[v.product_id].brand),
        Col("Hewan", lambda v: by_id[v.product_id].pet_type, width=8),
        Col(
            "Status produk",
            lambda v: "Aktif" if by_id[v.product_id].is_active else "Draf",
            width=12,
        ),
        Col("Varian aktif", lambda v: v.is_active, "bool", width=12),
        Col("Stok", lambda v: v.stock, "int", width=10),
        Col("Batas stok rendah", lambda v: v.low_stock_threshold, "int", width=16),
        Col("Stok rendah", lambda v: v.is_low_stock, "bool", width=12),
    ]
    _log(audit, "products", len(variants), q.model_dump(mode="json"))
    return xlsx_response("produk", build_xlsx("Produk", cols, variants))


@_route("/products/prices/export.xlsx", "product_prices", "Variant prices (.xlsx)")
async def product_prices(
    session: SessionDep,
    _user: Annotated[User, Depends(require_permission("products", "export"))],
    audit: AuditDep,
    q: Annotated[ProductFilters, Query()],
) -> Response:
    _, total = await catalog.list_products(session, _ONE, **filters_of(q))  # type: ignore[arg-type]
    check_size(total)
    items, _ = await catalog.list_products(session, _ONE, limit=MAX_ROWS, **filters_of(q))  # type: ignore[arg-type]
    rows: list[tuple[str, Any]] = []
    for item in items:
        read = await catalog.product_read(session, await catalog.get_product(session, item.id))
        rows.extend((read.name, v) for v in read.variants)
    check_size(len(rows))
    cols = [
        Col("Produk", lambda r: r[0], width=32),
        Col("Varian", lambda r: r[1].name, width=18),
        Col("SKU", lambda r: r[1].sku, width=18),
        Col("Harga", lambda r: r[1].price, "money", width=14),
        Col("Harga coret", lambda r: r[1].compare_at_price, "money", width=14),
        Col("Harga modal", lambda r: r[1].cost_price, "money", width=14),
        Col("Berat (g)", lambda r: r[1].weight_grams, "int", width=10),
        Col("Stok", lambda r: r[1].stock, "int", width=10),
    ]
    _log(audit, "product_prices", len(rows), q.model_dump(mode="json"))
    return xlsx_response("harga-produk", build_xlsx("Harga", cols, rows))


# ---------------------------------------------------------------- A3 inventory


@_route("/inventory/export.xlsx", "inventory", "Stock per variant (.xlsx)")
async def inventory(
    session: SessionDep,
    _user: Annotated[User, Depends(require_permission("inventory", "export"))],
    audit: AuditDep,
    q: Annotated[InventoryFilters, Query()],
) -> Response:
    _, total = await catalog.list_inventory(
        session, _ONE, q=q.q, low_stock=q.low_stock, product_id=q.product_id
    )
    check_size(total)
    items, _ = await catalog.list_inventory(
        session, _ONE, q=q.q, low_stock=q.low_stock, product_id=q.product_id, limit=MAX_ROWS
    )
    cols = [
        Col("Produk", lambda v: v.product_name, width=32),
        Col("Varian", lambda v: v.variant_name, width=18),
        Col("SKU", lambda v: v.sku, width=18),
        Col("Stok", lambda v: v.stock, "int", width=10),
        Col("Batas stok rendah", lambda v: v.low_stock_threshold, "int", width=16),
        Col("Stok rendah", lambda v: v.is_low_stock, "bool", width=12),
        Col("Aktif", lambda v: v.is_active, "bool", width=8),
        Col("Diperbarui", lambda v: v.updated_at, "datetime", width=18),
    ]
    _log(audit, "inventory", len(items), q.model_dump(mode="json"))
    return xlsx_response("stok", build_xlsx("Stok", cols, items))


# ---------------------------------------------------------------- A4 orders


@_route("/orders/export.xlsx", "orders", "Orders (.xlsx)")
async def orders(
    session: SessionDep,
    _user: Annotated[User, Depends(require_permission("orders", "export"))],
    audit: AuditDep,
    q: Annotated[OrderFilters, Query()],
) -> Response:
    _, total = await order_service.list_orders(session, _ONE, **q.filters())  # pyright: ignore[reportArgumentType]
    check_size(total)
    items = await order_service.all_orders(session, limit=MAX_ROWS, **q.filters())
    cols = [
        Col("No. pesanan", lambda o: o.number, width=18),
        Col("Tanggal", lambda o: o.created_at, "datetime", width=18),
        Col("Dibayar", lambda o: o.paid_at, "datetime", width=18),
        Col("Status", lambda o: o.status, width=16),
        Col("Pelanggan", lambda o: o.customer_name, width=22),
        Col("Email", lambda o: o.customer_email, width=28),
        Col("Jumlah barang", lambda o: o.item_count, "int", width=12),
        Col("Total", lambda o: o.total, "money", width=14),
        Col("Pembayaran", lambda o: o.payment_method, width=14),
        Col("Pengiriman", lambda o: o.shipping_tier, width=12),
        Col("Kurir", lambda o: o.courier_code, width=10),
        Col("Resi", lambda o: o.resi, width=18),
    ]
    _log(audit, "orders", len(items), q.model_dump(mode="json"))
    return xlsx_response("pesanan", build_xlsx("Pesanan", cols, items))


# ---------------------------------------------------------------- A5 payments


@_route("/payments/export.xlsx", "payments", "Payments (.xlsx)")
async def payments(
    session: SessionDep,
    _user: Annotated[User, Depends(require_permission("payments", "export"))],
    audit: AuditDep,
    q: Annotated[PaymentFilters, Query()],
) -> Response:
    async def run(limit: int | None) -> tuple[list[PaymentRead], int]:
        return await payment_service.list_payments(
            session,
            _ONE,
            q=q.q,
            status=q.status,
            method=q.method,
            date_from=q.date_from,
            date_to=q.date_to,
            limit=limit,
        )

    _, total = await run(None)
    check_size(total)
    items, _ = await run(MAX_ROWS)
    cols = [
        Col("No. pesanan", lambda p: p.order_number, width=18),
        Col("ID transaksi", lambda p: p.transaction_id, width=36),
        Col("Metode", lambda p: p.method, width=14),
        Col("Status", lambda p: p.status, width=12),
        Col("Jumlah", lambda p: p.gross_amount, "money", width=14),
        Col("Dibuat", lambda p: p.created_at, "datetime", width=18),
        Col("Dibayar", lambda p: p.paid_at, "datetime", width=18),
    ]
    _log(audit, "payments", len(items), q.model_dump(mode="json"))
    return xlsx_response("pembayaran", build_xlsx("Pembayaran", cols, items))


# ---------------------------------------------------------------- A6 customers


@_route("/customers/export.xlsx", "customers", "Customers (.xlsx)")
async def customers(
    session: SessionDep,
    _user: Annotated[User, Depends(require_permission("customers", "export"))],
    audit: AuditDep,
    q: Annotated[CustomerFilters, Query()],
) -> Response:
    args = {"q": q.q, "sort": q.sort, "date_from": q.date_from, "date_to": q.date_to}
    _, total = await customer_service.list_customers(session, _ONE, **args)  # type: ignore[arg-type]
    check_size(total)
    items, _ = await customer_service.list_customers(session, _ONE, limit=MAX_ROWS, **args)  # type: ignore[arg-type]
    cols = [
        Col("Email", lambda c: c.email, width=30),
        Col("Nama", lambda c: c.name, width=22),
        Col("Telepon", lambda c: c.phone, width=16),
        Col("Jumlah pesanan", lambda c: c.order_count, "int", width=14),
        Col("Total belanja", lambda c: c.total_spend, "money", width=16),
        Col("Pesanan terakhir", lambda c: c.last_order_at, "datetime", width=18),
        Col("Terdaftar", lambda c: c.created_at, "datetime", width=18),
        Col("Aktif", lambda c: c.is_active, "bool", width=8),
    ]
    _log(audit, "customers", len(items), q.model_dump(mode="json"))
    return xlsx_response("pelanggan", build_xlsx("Pelanggan", cols, items))


# ---------------------------------------------------------------- A8, A9 reports


@_route("/reports/sales/export.xlsx", "sales", "Sales report (.xlsx)")
async def sales(
    session: SessionDep,
    _user: Annotated[User, Depends(require_permission("reports", "export"))],
    audit: AuditDep,
    q: Annotated[SalesParams, Query()],
) -> Response:
    report = await report_service.sales_report(session, q.date_from, q.date_to, q.granularity)
    cols = [
        Col("Periode", lambda p: p.period, "date", width=12),
        Col("Pesanan", lambda p: p.orders, "int", width=10),
        Col("Barang", lambda p: p.items, "int", width=10),
        Col("Pendapatan", lambda p: p.revenue, "money", width=16),
        Col("Pendapatan produk", lambda p: p.product_revenue, "money", width=18),
        Col("Diskon", lambda p: p.discount, "money", width=14),
        Col("Rata-rata pesanan", lambda p: p.average_order_value, "money", width=16),
    ]
    _log(audit, "sales", len(report.points), q.model_dump(mode="json"))
    return xlsx_response("laporan-penjualan", build_xlsx("Penjualan", cols, [*report.points]))


@_route("/reports/best-sellers/export.xlsx", "best_sellers", "Best sellers (.xlsx)")
async def best_sellers(
    session: SessionDep,
    _user: Annotated[User, Depends(require_permission("reports", "export"))],
    audit: AuditDep,
    q: Annotated[BestParams, Query()],
) -> Response:
    report = await report_service.best_sellers(
        session, q.date_from, q.date_to, by=q.by, level=q.level, limit=q.limit
    )
    cols = [
        Col("Peringkat", lambda b: b.rank, "int", width=10),
        Col("Produk", lambda b: b.product_name, width=32),
        Col("Varian", lambda b: b.variant_name, width=18),
        Col("SKU", lambda b: b.sku, width=18),
        Col("Terjual", lambda b: b.quantity, "int", width=10),
        Col("Pendapatan", lambda b: b.revenue, "money", width=16),
    ]
    _log(audit, "best_sellers", len(report.items), q.model_dump(mode="json"))
    return xlsx_response("produk-terlaris", build_xlsx("Terlaris", cols, report.items))


# ---------------------------------------------------------------- A16 activity (SUPERADMIN)


@_route("/activity/export.xlsx", "activity", "Activity log (.xlsx)")
async def activity(
    session: SessionDep,
    _user: Annotated[User, Depends(require_superadmin("activity", "export"))],
    audit: AuditDep,
    q: Annotated[ActivityFilters, Query()],
) -> Response:
    args = q.model_dump(exclude={"page", "page_size"})
    _, total = await activity_service.list_activity(session, _ONE, **args)
    check_size(total)
    rows, _ = await activity_service.list_activity(session, _ONE, limit=MAX_ROWS, **args)
    cols = [
        Col("Waktu", lambda r: r.created_at, "datetime", width=18),
        Col("Email", lambda r: r.user_email, width=28),
        Col("Peran", lambda r: r.role_names, width=18),
        Col("Menu", lambda r: r.menu_key, width=12),
        Col("Aksi", lambda r: r.action, width=10),
        Col("Diizinkan", lambda r: r.granted, "bool", width=10),
        Col("Data", lambda r: r.entity, width=14),
        Col("ID data", lambda r: r.entity_id, width=36),
        Col("Status HTTP", lambda r: r.status_code, "int", width=10),
        Col("IP", lambda r: r.ip, width=16),
        Col("Path", lambda r: r.path, width=40),
    ]
    _log(audit, "activity", len(rows), q.model_dump(mode="json"))
    return xlsx_response("log-aktivitas", build_xlsx("Aktivitas", cols, rows))


# ---------------------------------------------------------------- A18 marketplace pricing (R23)

_PRICING_ERRORS = {
    "NO_COST_PRICE": "Harga modal (HPP) belum diisi",
    "NO_FEE_SET": "Belum ada tarif untuk tanggal ini",
    "RATE_TOO_HIGH": "Total potongan 100% atau lebih",
}


@_route("/marketplace/pricing/export.xlsx", "marketplace_pricing", "Marketplace prices (.xlsx)")
async def marketplace_pricing_export(
    session: SessionDep,
    _user: Annotated[User, Depends(require_permission("marketplace", "export"))],
    audit: AuditDep,
    q: Annotated[PricingParams, Query()],
) -> Response:
    """One row per variant and platform, so the client can filter and sum per platform."""
    _, total = await marketplace_pricing.list_pricing(
        session, q.model_copy(update={"page_size": 1})
    )
    check_size(total * (1 if q.platform else len(PLATFORM_LABELS)))
    items, _ = await marketplace_pricing.list_pricing(session, q, limit=MAX_ROWS)
    rows: list[tuple[VariantPricing, PlatformPrice]] = [(v, p) for v in items for p in v.platforms]
    check_size(len(rows))
    cols = [
        Col("Produk", lambda r: r[0].product_name, width=32),
        Col("Varian", lambda r: r[0].variant_name, width=18),
        Col("SKU", lambda r: r[0].sku, width=18),
        Col("Kategori", lambda r: r[0].category_name, width=18),
        Col("Platform", lambda r: PLATFORM_LABELS[r[1].platform], width=14),
        Col("Tarif dipakai", lambda r: r[1].fee_set.name if r[1].fee_set else None, width=28),
        Col(
            "Program",
            lambda r: r[1].fee_set.seller_program if r[1].fee_set else None,
            width=24,
        ),
        Col(
            "Tarif berlaku",
            lambda r: r[1].fee_set.effective_from if r[1].fee_set else None,
            "date",
            width=12,
        ),
        Col("Harga toko", lambda r: r[0].shop_price, "money", width=14),
        Col("HPP", lambda r: r[0].hpp, "money", width=14),
        Col("Target penghasilan", lambda r: r[0].target_payout, "money", width=16),
        Col("Harga rekomendasi", lambda r: r[1].recommended_price, "money", width=16),
        Col("Estimasi penghasilan", lambda r: r[1].estimated_payout, "money", width=18),
        Col("Penghasilan akhir", lambda r: r[1].final_payout, "money", width=16),
        Col("Laba", lambda r: r[1].profit, "money", width=14),
        Col(
            "Margin %",
            lambda r: None if r[1].margin_bp is None else f"{r[1].margin_bp / 100:.2f}",
            width=10,
        ),
        Col("Harga tayang", lambda r: r[1].listed_price, "money", width=14),
        Col("Di bawah rekomendasi", lambda r: r[1].below_recommendation, "bool", width=12),
        Col("Catatan", lambda r: _PRICING_ERRORS.get(r[1].error or ""), width=28),
    ]
    _log(audit, "marketplace_pricing", len(rows), q.model_dump(mode="json"))
    return xlsx_response("harga-marketplace", build_xlsx("Harga marketplace", cols, rows))
