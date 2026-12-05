import io
from datetime import UTC, datetime, timedelta

import httpx
import numpy as np
import pytest
import respx
from PIL import Image
from sqlalchemy import select

from app.ai.describe import Description
from app.ai.llama_swap import AssistError
from app.config import get_settings
from app.images import storage
from app.images.cutout import Cutter
from app.jobs import STALE_ERROR, claim_next, enqueue, fail, finish
from app.models import (
    ImageStatus,
    Item,
    ItemImage,
    ItemStatus,
    Job,
    JobKind,
    JobStatus,
    SyncState,
)
from app.pipeline import process
from app import worker

REVALIDATE_URL = "http://client.test/api/revalidate"


@pytest.fixture(autouse=True)
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("MEDIA_DIR", str(tmp_path))
    monkeypatch.delenv("CLIENT_REVALIDATE_URL", raising=False)
    monkeypatch.delenv("REVALIDATE_TOKEN", raising=False)
    get_settings.cache_clear()
    yield tmp_path
    get_settings.cache_clear()


@pytest.fixture
def revalidate_env(monkeypatch):
    monkeypatch.setenv("CLIENT_REVALIDATE_URL", REVALIDATE_URL)
    monkeypatch.setenv("REVALIDATE_TOKEN", "tok")
    get_settings.cache_clear()


def jpeg_bytes(size=(600, 400)):
    buf = io.BytesIO()
    Image.new("RGB", size, (180, 90, 140)).save(buf, "JPEG")
    return buf.getvalue()


class FakeImmich:
    def __init__(self, data=None):
        self.data = data or jpeg_bytes()
        self.calls = []

    def download_original(self, asset_id):
        self.calls.append(asset_id)
        return self.data


def half_mask(img):
    a = np.zeros((img.height, img.width), np.uint8)
    a[:, : img.width // 2] = 255
    return Image.fromarray(a, "L")


def broken_mask(img):
    raise RuntimeError("model exploded")


def desc(**kw):
    base = dict(
        name_en="Lilac bow",
        name_vi="Nơ tím",
        description_en="A bow.",
        description_vi="Một cái nơ.",
        features_en=["soft"],
        features_vi=["mềm"],
        alt_en="A lilac bow charm",
        alt_vi="Charm nơ tím",
        form="clasp",
        colors=["lilac"],
        motifs=["bow"],
    )
    base.update(kw)
    return Description(**base)


@pytest.fixture
def ai_ok(monkeypatch):
    seen = []

    async def fake(png):
        seen.append(png)
        return desc()

    monkeypatch.setattr(process, "describe_image", fake)
    return seen


@pytest.fixture
def ai_down(monkeypatch):
    async def fake(png):
        raise AssistError("unreachable", "down")

    monkeypatch.setattr(process, "describe_image", fake)


def new_image(session, asset="a1", item=None):
    if item is None:
        item = Item(status=ItemStatus.new)
        session.add(item)
        session.flush()
    image = ItemImage(
        item_id=item.id, position=len(item.images), immich_asset_id=asset, status=ImageStatus.new
    )
    session.add(image)
    session.flush()
    session.refresh(item)
    enqueue(session, JobKind.process_image, image.id)
    session.flush()
    return image


def run(session, immich=None, mask=half_mask):
    return worker.run_one(session, immich or FakeImmich(), Cutter(mask_fn=mask))


def jobs(session, kind=None):
    q = select(Job).order_by(Job.id)
    if kind:
        q = q.where(Job.kind == kind)
    return session.scalars(q).all()


# --- queue --------------------------------------------------------------------


def test_enqueue_dedupes(session):
    a = enqueue(session, JobKind.process_image, 1)
    assert enqueue(session, JobKind.process_image, 1).id == a.id
    assert enqueue(session, JobKind.cutout_image, 1).id != a.id


def test_claim_next_order_and_run_after(session):
    now = datetime.now(UTC)
    later = enqueue(session, JobKind.describe_item, 1, run_after=now + timedelta(minutes=10))
    first = enqueue(session, JobKind.describe_item, 2, run_after=now - timedelta(minutes=2))
    second = enqueue(session, JobKind.describe_item, 3, run_after=now - timedelta(minutes=1))
    assert claim_next(session).id == first.id
    assert first.status == JobStatus.running and first.locked_at is not None
    assert first.attempts == 0
    assert claim_next(session).id == second.id
    assert claim_next(session) is None
    assert later.status == JobStatus.queued


def test_stale_running_job_is_reclaimed(session):
    now = datetime.now(UTC)
    stale = enqueue(session, JobKind.describe_item, 1)
    stale.status = JobStatus.running
    stale.locked_at = now - timedelta(minutes=31)
    fresh = enqueue(session, JobKind.describe_item, 2)
    fresh.status = JobStatus.running
    fresh.locked_at = now - timedelta(minutes=5)
    session.flush()
    seen = []
    # Reclaiming counts the dead run as a failed attempt: back to queued with backoff.
    assert claim_next(session, now=now, on_stale=lambda j, e: seen.append((j.id, e))) is None
    assert stale.status == JobStatus.queued and stale.attempts == 1
    assert stale.last_error == STALE_ERROR and seen == [(stale.id, STALE_ERROR)]
    assert fresh.status == JobStatus.running
    got = claim_next(session, now=now + timedelta(minutes=2))
    assert got.id == stale.id and got.status == JobStatus.running


def test_job_reclaimed_five_times_ends_failed(session):
    job = enqueue(session, JobKind.describe_item, 1)
    now = datetime.now(UTC)
    for _ in range(5):
        job.status = JobStatus.running
        job.locked_at = now - timedelta(minutes=31)
        session.flush()
        claim_next(session, now=now)
    assert job.status == JobStatus.failed and job.attempts == 5
    assert job.last_error == STALE_ERROR


def test_stale_process_job_marks_image_failed(session):
    image = new_image(session)
    job = jobs(session)[0]
    job.status = JobStatus.running
    job.locked_at = datetime.now(UTC) - timedelta(minutes=31)
    session.flush()
    assert run(session) is False
    session.refresh(image)
    assert image.status == ImageStatus.failed and image.error == STALE_ERROR
    assert image.item.status == ItemStatus.failed


def test_fail_backoff_then_failed(session):
    job = enqueue(session, JobKind.describe_item, 1)
    expected = [1, 5, 30, 120]
    for n, minutes in enumerate(expected, start=1):
        before = datetime.now(UTC)
        fail(job, "boom")
        assert job.attempts == n and job.status == JobStatus.queued
        assert job.last_error == "boom" and job.locked_at is None
        delta = job.run_after - before
        assert timedelta(minutes=minutes) - timedelta(seconds=5) < delta
        assert delta < timedelta(minutes=minutes) + timedelta(seconds=5)
    fail(job, "boom")
    assert job.attempts == 5 and job.status == JobStatus.failed


def test_finish(session):
    job = enqueue(session, JobKind.describe_item, 1)
    claim_next(session)
    finish(job)
    assert job.status == JobStatus.done and job.locked_at is None


# --- process_image ------------------------------------------------------------


def test_process_publishes_with_ai_text(session, ai_ok, env):
    image = new_image(session)
    assert run(session) is True
    session.refresh(image)
    item = image.item
    assert image.status == ImageStatus.ready
    assert (image.width, image.height) == (600, 400)
    assert image.blur.startswith("data:image/webp;base64,")
    assert image.original_path and image.cutout_path
    for name in ("original.jpg", "cutout.png", "w480.webp", "w960.webp", "w1600.webp"):
        assert (env / str(image.id) / name).exists(), name
    assert Image.open(env / str(image.id) / "original.jpg").format == "JPEG"
    assert Image.open(env / str(image.id) / "cutout.png").mode == "RGBA"
    assert item.status == ItemStatus.published and item.published_at is not None
    assert item.name_en == "Lilac bow" and item.name_vi == "Nơ tím"
    assert item.slug == "lilac-bow"
    assert image.alt_en == "A lilac bow charm"
    # AI got a PNG no larger than 1024 px
    sent = Image.open(io.BytesIO(ai_ok[0]))
    assert sent.format == "PNG" and max(sent.size) <= 1024
    assert [j.status for j in jobs(session)] == [JobStatus.done]


def test_process_publishes_placeholder_when_ai_down(session, ai_down):
    image = new_image(session)
    run(session)
    session.refresh(image)
    item = image.item
    assert item.status == ItemStatus.published
    assert item.name_en == f"RyChi charm #{item.id}"
    assert item.name_vi == f"Charm RyChi #{item.id}"
    queued = jobs(session, JobKind.describe_item)
    assert len(queued) == 1 and queued[0].target_id == item.id
    assert queued[0].status == JobStatus.queued
    assert queued[0].run_after > datetime.now(UTC) + timedelta(minutes=29)


def test_process_placeholder_when_ai_returns_junk(session, monkeypatch):
    async def junk(png):
        return None

    monkeypatch.setattr(process, "describe_image", junk)
    image = new_image(session)
    run(session)
    session.refresh(image)
    assert image.item.name_en == f"RyChi charm #{image.item.id}"
    assert len(jobs(session, JobKind.describe_item)) == 1


def test_process_does_not_redescribe_named_item(session, ai_ok):
    item = Item(status=ItemStatus.published, name_en="Mint bear", name_vi="Gấu")
    session.add(item)
    session.flush()
    new_image(session, item=item)
    run(session)
    assert ai_ok == []
    assert item.name_en == "Mint bear"


def test_process_keeps_owner_hidden_item_hidden(session, ai_ok):
    image = new_image(session)
    image.item.status = ItemStatus.hidden
    image.item.provenance = {"hidden": "owner"}
    session.flush()
    run(session)
    session.refresh(image)
    assert image.status == ImageStatus.ready
    assert image.item.status == ItemStatus.hidden


def test_process_publishes_item_hidden_by_sync(session, ai_ok):
    # Sync hid the item (its photo left the album, then came back) before the photo was processed.
    image = new_image(session)
    image.item.status = ItemStatus.hidden
    session.flush()
    run(session)
    session.refresh(image)
    assert image.status == ImageStatus.ready
    assert image.item.status == ItemStatus.published
    assert image.item.published_at is not None


def test_process_keeps_item_hidden_while_its_photo_is_out_of_the_album(session, ai_ok):
    image = new_image(session)
    image.item.status = ItemStatus.hidden
    image.hidden = True
    image.provenance = {"album": "removed"}
    session.flush()
    run(session)
    session.refresh(image)
    assert image.status == ImageStatus.ready
    assert image.item.status == ItemStatus.hidden


def test_cutout_failure_marks_failed_and_retries(session, ai_ok):
    image = new_image(session)
    job = jobs(session)[0]
    run(session, mask=broken_mask)
    session.refresh(job)
    session.refresh(image)
    assert job.attempts == 1 and job.status == JobStatus.queued
    assert image.status == ImageStatus.failed and "model exploded" in image.error
    assert image.item.status == ItemStatus.failed and "model exploded" in image.item.error
    # second failure: 1 -> 2, retry in about 5 min
    job.run_after = datetime.now(UTC) - timedelta(seconds=1)
    session.flush()
    before = datetime.now(UTC)
    run(session, mask=broken_mask)
    session.refresh(job)
    assert job.attempts == 2 and job.status == JobStatus.queued
    delta = job.run_after - before
    assert timedelta(minutes=5) - timedelta(seconds=10) < delta < timedelta(minutes=5, seconds=10)
    # a later success clears the failure
    job.run_after = datetime.now(UTC) - timedelta(seconds=1)
    session.flush()
    run(session)
    session.refresh(image)
    session.refresh(image.item)
    assert image.status == ImageStatus.ready and image.error is None
    assert image.item.status == ItemStatus.published and image.item.error is None


def test_cutout_image_rerun_from_original(session, ai_ok, env):
    image = new_image(session)
    run(session)
    immich = FakeImmich()
    cut_before = (env / str(image.id) / "cutout.png").read_bytes()
    enqueue(session, JobKind.cutout_image, image.id)

    def full_mask(img):
        return Image.new("L", img.size, 255)

    run(session, immich=immich, mask=full_mask)
    assert immich.calls == []  # re-run uses saved original.jpg
    assert (env / str(image.id) / "cutout.png").read_bytes() != cut_before
    session.refresh(image)
    assert image.status == ImageStatus.ready
    assert len(ai_ok) == 1  # named item: no re-describe


def test_worker_survives_missing_target(session):
    enqueue(session, JobKind.process_image, 999999)
    enqueue(session, JobKind.describe_item, 999999)
    assert run(session) is True
    assert run(session) is True
    assert all(j.status == JobStatus.done for j in jobs(session))
    assert run(session) is False


# --- describe_item ------------------------------------------------------------


def make_ready_item(session, env, n_images=2):
    item = Item(status=ItemStatus.published)
    session.add(item)
    session.flush()
    for pos in range(n_images):
        img = ItemImage(item_id=item.id, position=pos, status=ImageStatus.ready)
        session.add(img)
        session.flush()
        buf = io.BytesIO()
        Image.new("RGBA", (1800, 1200), (10, 20, 30, 255)).save(buf, "PNG")
        storage.save_bytes(img.id, "cutout.png", buf.getvalue())
        img.cutout_path = f"{img.id}/cutout.png"
    session.flush()
    session.refresh(item)
    return item


def test_describe_item_applies_and_fills_alt(session, ai_ok, env):
    item = make_ready_item(session, env, n_images=3)
    main, second, third = item.images
    from app.items import owner_edit_image

    owner_edit_image(third, {"alt_en": "owner alt"})
    enqueue(session, JobKind.describe_item, item.id)
    run(session)
    session.refresh(item)
    assert item.name_en == "Lilac bow"
    assert main.alt_en == "A lilac bow charm"
    assert second.alt_en == "A lilac bow charm" and second.provenance["alt_en"] == "ai"
    assert third.alt_en == "owner alt" and third.alt_vi == "Charm nơ tím"
    assert max(Image.open(io.BytesIO(ai_ok[0])).size) <= 1024


def test_describe_item_ai_down_reschedules_without_burning_attempts(session, ai_down, env):
    item = make_ready_item(session, env, n_images=1)
    job = enqueue(session, JobKind.describe_item, item.id)
    run(session)
    session.refresh(item)
    assert item.name_en == f"RyChi charm #{item.id}"
    session.refresh(job)
    # same row put back: no new rows, no attempt used
    assert jobs(session) == [job]
    assert job.status == JobStatus.queued and job.attempts == 0
    assert job.run_after > datetime.now(UTC) + timedelta(minutes=29)


@respx.mock
def test_describe_retry_with_unchanged_placeholder_does_not_revalidate(
    session, ai_down, env, revalidate_env
):
    route = respx.post(REVALIDATE_URL).mock(return_value=httpx.Response(200))
    item = make_ready_item(session, env, n_images=1)
    job = enqueue(session, JobKind.describe_item, item.id)
    run(session)  # placeholder applied: visible change
    assert route.call_count == 1
    session.refresh(job)
    job.run_after = datetime.now(UTC) - timedelta(seconds=1)
    session.flush()
    run(session)  # AI still down, placeholder unchanged
    assert route.call_count == 1
    assert len(jobs(session)) == 1


def test_describe_item_uses_first_ready_visible_image_for_alt(session, ai_ok, env):
    item = make_ready_item(session, env, n_images=3)
    first, second, third = item.images
    first.status = ImageStatus.failed
    second.hidden = True
    session.flush()
    enqueue(session, JobKind.describe_item, item.id)
    run(session)
    session.refresh(item)
    assert third.alt_en == "A lilac bow charm" and third.provenance["alt_en"] == "ai"
    assert first.alt_en is None  # not ready: no alt for a photo nobody described
    assert second.alt_en == "A lilac bow charm"  # hidden but ready: gets the empty-alt fill


def test_describe_item_ai_down_keeps_existing_name(session, ai_down, env):
    item = make_ready_item(session, env, n_images=1)
    item.name_en = "Old AI name"
    session.flush()
    enqueue(session, JobKind.describe_item, item.id)
    run(session)
    session.refresh(item)
    assert item.name_en == "Old AI name"


# --- revalidate ---------------------------------------------------------------


@respx.mock
def test_revalidate_called_on_publish(session, ai_ok, revalidate_env):
    route = respx.post(REVALIDATE_URL).mock(return_value=httpx.Response(200))
    image = new_image(session)
    run(session)
    assert route.call_count == 1
    req = route.calls[0].request
    assert req.headers["x-revalidate-token"] == "tok"
    import json

    assert json.loads(req.content) == {"item_id": image.item_id}


@respx.mock
def test_revalidate_errors_are_swallowed(session, ai_ok, revalidate_env):
    respx.post(REVALIDATE_URL).mock(side_effect=httpx.ConnectError("nope"))
    image = new_image(session)
    run(session)
    session.refresh(image)
    assert image.item.status == ItemStatus.published


def test_revalidate_skipped_without_url():
    process.revalidate(1)  # no URL configured: no request, no error


# --- worker sync scheduling ----------------------------------------------------


def test_sync_runs_when_due_or_requested(session, monkeypatch):
    calls = []

    def fake_sync(sess, immich):
        calls.append(1)
        from app.pipeline.sync import SyncResult

        return SyncResult()

    monkeypatch.setattr(worker, "sync_once", fake_sync)
    monkeypatch.setattr(worker, "immich_from_settings", lambda: None)
    t = worker.maybe_sync(session, last_sync=None, now=1000.0)
    assert t == 1000.0 and len(calls) == 1
    assert worker.maybe_sync(session, last_sync=1000.0, now=1010.0) == 1000.0
    assert len(calls) == 1
    session.merge(SyncState(id=1, sync_requested=True))
    session.flush()
    assert worker.maybe_sync(session, last_sync=1000.0, now=1020.0) == 1020.0
    assert len(calls) == 2
    assert worker.maybe_sync(session, last_sync=1000.0, now=1000.0 + 900) == 1900.0
    assert len(calls) == 3


@respx.mock
def test_sync_revalidates_when_visibility_changes(session, monkeypatch, revalidate_env):
    route = respx.post(REVALIDATE_URL).mock(return_value=httpx.Response(200))
    from app.pipeline.sync import SyncResult

    results = iter([SyncResult(new=1), SyncResult(hidden=1)])
    monkeypatch.setattr(worker, "sync_once", lambda s, i: next(results))
    monkeypatch.setattr(worker, "immich_from_settings", lambda: None)
    worker.maybe_sync(session, last_sync=None, now=0.0)
    assert route.call_count == 0
    worker.maybe_sync(session, last_sync=None, now=0.0)
    assert route.call_count == 1
    import json

    assert json.loads(route.calls[0].request.content) == {"all": True}


# --- owner edits made during the AI call survive -----------------------------------


@pytest.fixture
def committed(engine):
    """A real committed session (no rollback fixture) so a second session can race it."""
    from sqlalchemy.orm import Session as OrmSession

    s = OrmSession(engine)
    created: list[int] = []
    yield s, created
    s.rollback()
    for item_id in created:
        s.query(Job).filter(Job.target_id == item_id, Job.kind == JobKind.describe_item).delete()
        img_ids = [i for (i,) in s.query(ItemImage.id).filter(ItemImage.item_id == item_id)]
        s.query(Job).filter(Job.target_id.in_(img_ids)).delete()
        s.query(Item).filter(Item.id == item_id).delete()
    s.commit()
    s.close()


def owner_edits_during_ai(engine, monkeypatch, item_id_box):
    """describe_image stub that commits an owner edit from another session, then answers."""
    from sqlalchemy.orm import Session as OrmSession

    from app.items import owner_edit, owner_edit_image

    async def fake(png):
        with OrmSession(engine) as other:
            item = other.get(Item, item_id_box[0])
            owner_edit(item, {"name_en": "Owner name"})
            owner_edit_image(item.images[0], {"alt_en": "Owner alt"})
            other.commit()
        return desc()

    monkeypatch.setattr(process, "describe_image", fake)


def test_owner_edit_during_describe_item_survives(committed, engine, monkeypatch, env):
    s, created = committed
    item = make_ready_item(s, env, n_images=1)
    s.commit()
    created.append(item.id)
    owner_edits_during_ai(engine, monkeypatch, [item.id])
    enqueue(s, JobKind.describe_item, item.id)
    s.commit()
    run(s)
    s.expire_all()
    item = s.get(Item, item.id)
    assert item.name_en == "Owner name" and item.provenance["name_en"] == "owner"
    assert item.name_vi == "Nơ tím"  # AI still fills the fields the owner didn't touch
    main = item.images[0]
    assert main.alt_en == "Owner alt" and main.provenance["alt_en"] == "owner"
    assert main.alt_vi == "Charm nơ tím"


def test_owner_edit_during_process_image_survives(committed, engine, monkeypatch, env):
    s, created = committed
    image = new_image(s)
    s.commit()
    created.append(image.item_id)
    owner_edits_during_ai(engine, monkeypatch, [image.item_id])
    run(s)
    s.expire_all()
    item = s.get(Item, image.item_id)
    assert item.status == ItemStatus.published
    assert item.name_en == "Owner name" and item.provenance["name_en"] == "owner"
    assert item.images[0].alt_en == "Owner alt"
    assert item.images[0].provenance["alt_en"] == "owner"


# --- AI downtime is visible in the admin status ("Retrying: ...") -------------------


def test_ai_down_records_reason_on_the_retry_job(session, ai_down):
    new_image(session)
    run(session)
    (queued,) = jobs(session, JobKind.describe_item)
    assert queued.status == JobStatus.queued and queued.attempts == 0
    assert queued.last_error == "AI unavailable (unreachable): down"


def test_ai_junk_reply_records_reason_on_the_retry_job(session, monkeypatch):
    async def junk(png):
        return None

    monkeypatch.setattr(process, "describe_image", junk)
    new_image(session)
    run(session)
    (queued,) = jobs(session, JobKind.describe_item)
    assert queued.last_error == "AI reply was unusable"


def test_describe_item_ai_down_records_reason_on_postponed_job(session, ai_down, env):
    item = make_ready_item(session, env, n_images=1)
    job = enqueue(session, JobKind.describe_item, item.id)
    run(session)
    session.refresh(job)
    assert job.status == JobStatus.queued and job.attempts == 0
    assert job.last_error == "AI unavailable (unreachable): down"


def test_ai_rejected_reply_names_the_term_on_the_retry_job(session, monkeypatch):
    from app.ai.describe import RejectedReply

    async def gilded(png):
        raise RejectedReply("AI reply mentioned 'mạ vàng'")

    monkeypatch.setattr(process, "describe_image", gilded)
    image = new_image(session)
    run(session)
    session.refresh(image)
    assert image.item.name_en == f"RyChi charm #{image.item.id}"
    (queued,) = jobs(session, JobKind.describe_item)
    assert queued.status == JobStatus.queued
    assert queued.last_error == "AI reply mentioned 'mạ vàng'"


def test_describe_item_skips_ai_when_owner_wrote_all_text(session, ai_ok, env):
    from app.items import ITEM_TEXT_FIELDS

    item = make_ready_item(session, env, n_images=1)
    item.name_en = "Owner name"
    item.provenance = {f: "owner" for f in ITEM_TEXT_FIELDS}
    session.flush()
    job = enqueue(session, JobKind.describe_item, item.id)
    run(session)
    session.refresh(job)
    session.refresh(item)
    assert ai_ok == []  # no AI call
    assert job.status == JobStatus.done and job.last_error is None
    assert jobs(session, JobKind.describe_item) == [job]  # no retry queued
    assert item.name_en == "Owner name"


def test_describe_item_still_runs_when_one_text_field_is_ai(session, ai_ok, env):
    from app.items import ITEM_TEXT_FIELDS

    item = make_ready_item(session, env, n_images=1)
    item.provenance = {f: "owner" for f in ITEM_TEXT_FIELDS if f != "features_vi"}
    session.flush()
    enqueue(session, JobKind.describe_item, item.id)
    run(session)
    assert len(ai_ok) == 1
