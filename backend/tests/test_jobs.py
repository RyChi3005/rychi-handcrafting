from app.jobs import enqueue
from app.models import JobKind, JobStatus


def test_enqueue_dedupes(session):
    a = enqueue(session, JobKind.describe_item, 5)
    b = enqueue(session, JobKind.describe_item, 5)
    assert a.id == b.id
    c = enqueue(session, JobKind.describe_item, 6)
    assert c.id != a.id
    a.status = JobStatus.running
    session.flush()
    assert enqueue(session, JobKind.describe_item, 5).id == a.id
    a.status = JobStatus.done
    session.flush()
    assert enqueue(session, JobKind.describe_item, 5).id != a.id
