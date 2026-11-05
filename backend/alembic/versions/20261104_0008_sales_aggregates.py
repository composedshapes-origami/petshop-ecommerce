"""Sales continuous aggregates for reports (A8, A9, A12, D5).

`sales_daily` and `sales_by_variant_daily` bucket `sales_events` by **WIB day**
(N7). With TimescaleDB they are continuous aggregates with real-time
aggregation (today is live) and a refresh policy. Without it (plain-Postgres
dev, tests) they are ordinary views with the same columns, so report queries
don't care which one they read.

Revision ID: 0008
Revises: 0007
Create Date: 2026-11-04
"""

import time
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.exc import DBAPIError

from alembic import op

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Plain SQL literals, no string building (D30). `orders` counts the first sales_events
# row of each order: +1 when paid, -1 when refunded.
SALES_DAILY_TS = """
CREATE MATERIALIZED VIEW sales_daily
WITH (timescaledb.continuous, timescaledb.materialized_only = false) AS
SELECT time_bucket(INTERVAL '1 day', time, 'Asia/Jakarta') AS day,
    sum(CASE WHEN is_first_of_order THEN (CASE WHEN quantity > 0 THEN 1 ELSE -1 END) ELSE 0 END)
      AS orders,
    sum(quantity) AS items,
    sum(gross) AS gross,
    sum(discount) AS discount,
    sum(gross - discount) AS product_revenue,
    sum(order_total) AS revenue
FROM sales_events GROUP BY 1
WITH NO DATA
"""

SALES_BY_VARIANT_TS = """
CREATE MATERIALIZED VIEW sales_by_variant_daily
WITH (timescaledb.continuous, timescaledb.materialized_only = false) AS
SELECT time_bucket(INTERVAL '1 day', time, 'Asia/Jakarta') AS day,
    product_id,
    variant_id,
    sum(quantity) AS quantity,
    sum(gross - discount) AS revenue
FROM sales_events GROUP BY 1, product_id, variant_id
WITH NO DATA
"""

POLICIES_TS = [
    """SELECT add_continuous_aggregate_policy('sales_daily',
        start_offset => INTERVAL '3 days', end_offset => INTERVAL '1 hour',
        schedule_interval => INTERVAL '30 minutes')""",
    """SELECT add_continuous_aggregate_policy('sales_by_variant_daily',
        start_offset => INTERVAL '3 days', end_offset => INTERVAL '1 hour',
        schedule_interval => INTERVAL '30 minutes')""",
]

SALES_DAILY_PLAIN = """
CREATE VIEW sales_daily AS
SELECT (date_trunc('day', time AT TIME ZONE 'Asia/Jakarta') AT TIME ZONE 'Asia/Jakarta') AS day,
    sum(CASE WHEN is_first_of_order THEN (CASE WHEN quantity > 0 THEN 1 ELSE -1 END) ELSE 0 END)
      AS orders,
    sum(quantity) AS items,
    sum(gross) AS gross,
    sum(discount) AS discount,
    sum(gross - discount) AS product_revenue,
    sum(order_total) AS revenue
FROM sales_events GROUP BY 1
"""

SALES_BY_VARIANT_PLAIN = """
CREATE VIEW sales_by_variant_daily AS
SELECT (date_trunc('day', time AT TIME ZONE 'Asia/Jakarta') AT TIME ZONE 'Asia/Jakarta') AS day,
    product_id,
    variant_id,
    sum(quantity) AS quantity,
    sum(gross - discount) AS revenue
FROM sales_events GROUP BY 1, product_id, variant_id
"""


def timescale_statements() -> list[str]:
    return [SALES_DAILY_TS, SALES_BY_VARIANT_TS, *POLICIES_TS]


def plain_statements() -> list[str]:
    return [SALES_DAILY_PLAIN, SALES_BY_VARIANT_PLAIN]


def _has_timescale() -> bool:
    bind = op.get_bind()
    return bool(
        bind.exec_driver_sql("SELECT 1 FROM pg_extension WHERE extname = 'timescaledb'").scalar()
    )


def upgrade() -> None:
    statements = timescale_statements() if _has_timescale() else plain_statements()
    if _has_timescale():
        # CREATE MATERIALIZED VIEW … WITH (timescaledb.continuous) can't run in a transaction.
        with op.get_context().autocommit_block():
            for sql in statements:
                op.execute(sql)
    else:
        for sql in statements:
            op.execute(sql)


def _drop_aggregate(view: str) -> None:
    """A background refresh can race the drop ("tuple concurrently deleted"), so retry."""
    for attempt in range(6):
        try:
            op.execute(sa.text(f"DROP MATERIALIZED VIEW IF EXISTS {view}"))
            return
        except DBAPIError:
            if attempt == 5:
                raise
            time.sleep(2)


def downgrade() -> None:
    if _has_timescale():
        with op.get_context().autocommit_block():
            # Stop the refresh jobs first so they can't run during the drop.
            for view in ("sales_by_variant_daily", "sales_daily"):
                op.execute(
                    sa.text(
                        "SELECT remove_continuous_aggregate_policy(:v, if_exists => true)"
                    ).bindparams(v=view)
                )
            for view in ("sales_by_variant_daily", "sales_daily"):
                _drop_aggregate(view)
    else:
        op.execute("DROP VIEW IF EXISTS sales_by_variant_daily")
        op.execute("DROP VIEW IF EXISTS sales_daily")
