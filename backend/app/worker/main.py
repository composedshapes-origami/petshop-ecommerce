"""Background worker (D14): scheduled jobs and the email outbox.

Same image as the API, started with `python -m app.worker.main`.
Jobs are added as milestones land:
- M4: expire unpaid orders + release stock (D9), send outbox emails every 30 s
- M5: refresh sales continuous aggregates (D5)
"""

import asyncio
import logging
import signal

from apscheduler.schedulers.asyncio import AsyncIOScheduler  # pyright: ignore[reportMissingTypeStubs]

log = logging.getLogger("worker")


async def heartbeat() -> None:
    log.info("worker alive")


def build_scheduler() -> AsyncIOScheduler:
    scheduler = AsyncIOScheduler(timezone="UTC")
    scheduler.add_job(heartbeat, "interval", minutes=5, id="heartbeat")  # pyright: ignore[reportUnknownMemberType]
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
