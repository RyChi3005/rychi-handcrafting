"""Job queue: enqueue (deduped), claim, finish, fail with backoff."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models import Job, JobKind, JobStatus

STALE_AFTER = timedelta(minutes=30)
# Delay before retry N (after the Nth failure); the failure after the last one is final.
BACKOFF = (
    timedelta(minutes=1),
    timedelta(minutes=5),
    timedelta(minutes=30),
    timedelta(hours=2),
)
MAX_ATTEMPTS = len(BACKOFF) + 1


def enqueue(
    session: Session, kind: JobKind, target_id: int, run_after: datetime | None = None
) -> Job:
    """Queue a job, or return the queued/running one already there for (kind, target_id)."""
    existing = session.scalars(
        select(Job)
        .where(
            Job.kind == kind,
            Job.target_id == target_id,
            Job.status.in_([JobStatus.queued, JobStatus.running]),
        )
        .limit(1)
    ).first()
    if existing is not None:
        return existing
    job = Job(kind=kind, target_id=target_id)
    if run_after is not None:
        job.run_after = run_after
    session.add(job)
    session.flush()
    return job


STALE_ERROR = "Worker stopped mid-job (lock older than 30 min)"


def claim_next(
    session: Session,
    now: datetime | None = None,
    on_stale: Callable[[Job, str], None] | None = None,
) -> Job | None:
    """Lock and mark running the next due job.

    Running jobs locked more than STALE_AFTER ago are reclaimed first: a worker died while
    running them, so each counts as a failed attempt (backoff, failed after MAX_ATTEMPTS)
    and `on_stale(job, err)` is called so the caller can record it on the target.
    """
    now = now or datetime.now(UTC)
    stale = session.scalars(
        select(Job)
        .where(
            Job.status == JobStatus.running,
            or_(Job.locked_at.is_(None), Job.locked_at < now - STALE_AFTER),
        )
        .order_by(Job.id)
        .with_for_update(skip_locked=True)
    ).all()
    for job in stale:
        fail(job, STALE_ERROR, now)
        if on_stale is not None:
            on_stale(job, STALE_ERROR)
    session.flush()

    job = session.scalars(
        select(Job)
        .where(Job.status == JobStatus.queued, Job.run_after <= now)
        .order_by(Job.run_after, Job.id)
        .limit(1)
        .with_for_update(skip_locked=True)
    ).first()
    if job is None:
        return None
    job.status = JobStatus.running
    job.locked_at = now
    session.flush()
    return job


def finish(job: Job) -> None:
    job.status = JobStatus.done
    job.locked_at = None


def fail(job: Job, err: str, now: datetime | None = None) -> None:
    """Count a failed attempt: retry later with backoff, or give up after MAX_ATTEMPTS."""
    job.attempts = (job.attempts or 0) + 1
    job.last_error = err
    job.locked_at = None
    if job.attempts >= MAX_ATTEMPTS:
        job.status = JobStatus.failed
        return
    job.status = JobStatus.queued
    job.run_after = (now or datetime.now(UTC)) + BACKOFF[job.attempts - 1]


def postpone(job: Job, delay: timedelta, now: datetime | None = None) -> None:
    """Put the job back in the queue for later without counting a failed attempt."""
    job.status = JobStatus.queued
    job.locked_at = None
    job.run_after = (now or datetime.now(UTC)) + delay
