"""Background worker: mirrors the Immich album and runs jobs one at a time.

Run with `python -m app.worker`. Stops cleanly on SIGTERM / SIGINT.
"""

import logging
import signal
import threading
import time

from sqlalchemy.orm import Session

from app.config import get_settings
from app.images.cutout import Cutter
from app.immich import Immich
from app.jobs import claim_next, fail, finish
from app.models import Job, SyncState
from app.pipeline.process import ALL, mark_failed, revalidate, run_job
from app.pipeline.sync import immich_from_settings, sync_once

log = logging.getLogger(__name__)

IDLE_SLEEP = 2.0


def maybe_sync(session: Session, last_sync: float | None, now: float) -> float | None:
    """Sync when the poll interval has passed or the owner asked; returns the new last-sync time."""
    state = session.get(SyncState, 1)
    requested = state is not None and state.sync_requested
    due = last_sync is None or now - last_sync >= get_settings().immich_poll_seconds
    if not (requested or due):
        return last_sync
    result = sync_once(session, immich_from_settings())  # clears sync_requested
    session.commit()
    log.info("Sync: %d new, %d hidden, %d unhidden", result.new, result.hidden, result.unhidden)
    if result.hidden or result.unhidden:
        revalidate(ALL)
    return now


def run_one(session: Session, immich: Immich | None, cutter: Cutter) -> bool:
    """Claim and run one job. False when nothing was due."""
    stale_targets: list[int | str | None] = []

    def on_stale(stale: Job, err: str) -> None:
        log.warning("Job %d (%s %d) was left running by a stopped worker", stale.id, stale.kind, stale.target_id)
        stale_targets.append(mark_failed(session, stale, err))

    job = claim_next(session, on_stale=on_stale)
    session.commit()  # the claim survives a crash; a stale claim counts as a failed attempt
    for target in stale_targets:
        revalidate(target)
    if job is None:
        return False
    job_id, kind, target = job.id, job.kind, job.target_id
    log.info("Job %d: %s %d", job_id, kind, target)
    try:
        # Done first; a handler may put it back (postpone). An exception rolls this back
        # with everything else.
        finish(job)
        session.flush()
        to_revalidate = run_job(session, job, immich, cutter)
        session.commit()
    except Exception as e:
        log.exception("Job %d (%s %d) failed", job_id, kind, target)
        session.rollback()
        err = f"{type(e).__name__}: {e}"
        job = session.get(Job, job_id)
        fail(job, err)
        to_revalidate = mark_failed(session, job, err)
        session.commit()
    revalidate(to_revalidate)
    return True


def main() -> None:
    from app.db import SessionLocal  # engine is created on import

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    stop = threading.Event()

    def on_signal(signum, _frame):
        log.info("Received signal %d, stopping after the current step", signum)
        stop.set()

    signal.signal(signal.SIGTERM, on_signal)
    signal.signal(signal.SIGINT, on_signal)

    cutter = Cutter()  # BiRefNet loads on the first cut
    immich = immich_from_settings()
    last_sync: float | None = None
    log.info("Worker started")
    while not stop.is_set():
        ran = False
        try:
            with SessionLocal() as session:
                last_sync = maybe_sync(session, last_sync, time.monotonic())
                if not stop.is_set():
                    ran = run_one(session, immich, cutter)
        except Exception:  # e.g. database down: log, back off, keep going
            log.exception("Worker step failed")
        if not ran:
            stop.wait(IDLE_SLEEP)
    log.info("Worker stopped")


if __name__ == "__main__":
    main()
