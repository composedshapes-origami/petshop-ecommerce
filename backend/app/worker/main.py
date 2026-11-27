"""Background worker (D14): scheduled jobs and the email outbox.

Same image as the API, started with `python -m app.worker.main`.
Jobs are added as milestones land:
- M4: expire unpaid orders + release stock (D9), every minute. Emails come later.
- M5: refresh sales continuous aggregates (D5)
- R24: marketplace sync, every 15 minutes
- R25: data retention, monthly on the 1st at 03:30 WIB
- R27: push alerts every minute, the push outbox every 10 seconds (PUSH_DELIVERY=worker)
"""

import asyncio
import logging
import signal

from apscheduler.schedulers.asyncio import AsyncIOScheduler  # pyright: ignore[reportMissingTypeStubs]

log = logging.getLogger("worker")


async def heartbeat() -> None:
    log.info("worker alive")


async def expire_unpaid_orders() -> None:
    """D9 backstop for missed Midtrans notifications (see services/payment_status.py)."""
    from app.core.db import SessionFactory
    from app.integrations.midtrans import get_payment_gateway
    from app.services.payment_status import expire_due

    async with SessionFactory() as session:
        result = await expire_due(session, get_payment_gateway(), limit=100)
    if result.checked:
        log.info("expire unpaid orders: %s", result.model_dump())


async def data_retention() -> None:
    """R25: remove business data older than the retention period. Monthly."""
    from app.core.db import SessionFactory
    from app.services.retention import purge

    async with SessionFactory() as session:
        result = await purge(session)
    log.info("data retention: %s", result)


async def marketplace_sync() -> None:
    """R24: import platform orders, push our stock. Does nothing until a platform is connected."""
    from app.core.db import SessionFactory
    from app.integrations.marketplaces import get_marketplace_channel
    from app.services.marketplace import sync_all

    async with SessionFactory() as session:
        results = await sync_all(session, get_marketplace_channel, commit=True)
    if results:
        log.info("marketplace sync: %s", [r.model_dump(exclude_none=True) for r in results])


async def push_alerts() -> None:
    """R27: expiry reminders, paid-but-not-processed orders, reorder dates, expiring
    platform connections, due broadcasts. Does nothing while push is off."""
    from app.core.db import SessionFactory
    from app.services.push import run_alerts

    async with SessionFactory() as session:
        result = await run_alerts(session)
    if any(vars(result).values()):
        log.info("push alerts: %s", vars(result))


async def push_outbox() -> None:
    """R27, D46: send what the API committed to the outbox."""
    from app.core.config import get_settings
    from app.services.push import deliver_pending

    if not get_settings().push_enabled:
        return
    result = await deliver_pending()
    if result.events:
        log.info("push sent: %s", vars(result))


def build_scheduler() -> AsyncIOScheduler:
    scheduler = AsyncIOScheduler(timezone="UTC")
    scheduler.add_job(heartbeat, "interval", minutes=5, id="heartbeat")  # pyright: ignore[reportUnknownMemberType]
    scheduler.add_job(  # pyright: ignore[reportUnknownMemberType]
        expire_unpaid_orders, "interval", minutes=1, id="expire_unpaid_orders", max_instances=1
    )
    scheduler.add_job(  # pyright: ignore[reportUnknownMemberType]
        push_alerts, "interval", minutes=1, id="push_alerts", max_instances=1
    )
    scheduler.add_job(  # pyright: ignore[reportUnknownMemberType]
        push_outbox, "interval", seconds=10, id="push_outbox", max_instances=1
    )
    scheduler.add_job(  # pyright: ignore[reportUnknownMemberType]
        marketplace_sync, "interval", minutes=15, id="marketplace_sync", max_instances=1
    )
    scheduler.add_job(  # pyright: ignore[reportUnknownMemberType]
        data_retention,
        "cron",
        day=1,
        hour=3,
        minute=30,
        timezone="Asia/Jakarta",  # after the 02:00 WIB backup (N4)
        id="data_retention",
        max_instances=1,
    )
    return scheduler


async def run() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    scheduler = build_scheduler()
    scheduler.start()
    log.info("worker started")
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, stop.set)
    await stop.wait()
    scheduler.shutdown(wait=False)
    log.info("worker stopped")


if __name__ == "__main__":
    asyncio.run(run())
