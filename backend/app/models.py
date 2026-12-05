import enum
from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


def _enum(cls: type[enum.Enum]) -> Enum:
    # Stored as plain strings (no native PG enum) so values are easy to extend.
    return Enum(cls, native_enum=False, length=16, values_callable=lambda e: [m.value for m in e])


class ItemStatus(enum.StrEnum):
    new = "new"
    processing = "processing"
    published = "published"
    hidden = "hidden"
    failed = "failed"


class ImageStatus(enum.StrEnum):
    new = "new"
    processing = "processing"
    ready = "ready"
    failed = "failed"


class JobKind(enum.StrEnum):
    process_image = "process_image"
    describe_item = "describe_item"
    cutout_image = "cutout_image"


class JobStatus(enum.StrEnum):
    queued = "queued"
    running = "running"
    done = "done"
    failed = "failed"


class Item(Base):
    __tablename__ = "items"

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str | None] = mapped_column(String(200))
    status: Mapped[ItemStatus] = mapped_column(
        _enum(ItemStatus), default=ItemStatus.new, server_default=ItemStatus.new.value
    )
    name_en: Mapped[str | None] = mapped_column(String(200))
    name_vi: Mapped[str | None] = mapped_column(String(200))
    description_en: Mapped[str | None] = mapped_column(Text)
    description_vi: Mapped[str | None] = mapped_column(Text)
    features_en: Mapped[list[str]] = mapped_column(
        ARRAY(String), default=list, server_default="{}"
    )
    features_vi: Mapped[list[str]] = mapped_column(
        ARRAY(String), default=list, server_default="{}"
    )
    form: Mapped[str | None] = mapped_column(String(16))
    colors: Mapped[list[str]] = mapped_column(ARRAY(String), default=list, server_default="{}")
    motifs: Mapped[list[str]] = mapped_column(ARRAY(String), default=list, server_default="{}")
    # field name -> "ai" | "owner"
    provenance: Mapped[dict[str, str]] = mapped_column(
        JSONB, default=dict, server_default="{}"
    )
    featured: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    sort_order: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    error: Mapped[str | None] = mapped_column(Text)

    images: Mapped[list["ItemImage"]] = relationship(
        back_populates="item", order_by="ItemImage.position", cascade="all, delete-orphan"
    )


class ItemImage(Base):
    __tablename__ = "item_images"

    id: Mapped[int] = mapped_column(primary_key=True)
    item_id: Mapped[int] = mapped_column(ForeignKey("items.id", ondelete="CASCADE"), index=True)
    position: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    immich_asset_id: Mapped[str | None] = mapped_column(String(64), unique=True)
    taken_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    source_checksum: Mapped[str | None] = mapped_column(String(128))
    original_path: Mapped[str | None] = mapped_column(Text)
    cutout_path: Mapped[str | None] = mapped_column(Text)
    width: Mapped[int | None] = mapped_column(Integer)
    height: Mapped[int | None] = mapped_column(Integer)
    blur: Mapped[str | None] = mapped_column(Text)  # data URL
    alt_en: Mapped[str | None] = mapped_column(Text)
    alt_vi: Mapped[str | None] = mapped_column(Text)
    label_en: Mapped[str | None] = mapped_column(String(200))
    label_vi: Mapped[str | None] = mapped_column(String(200))
    # field name -> "ai" | "owner" (alt_en, alt_vi, ...)
    provenance: Mapped[dict[str, str]] = mapped_column(
        JSONB, default=dict, server_default="{}"
    )
    hidden: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    status: Mapped[ImageStatus] = mapped_column(
        _enum(ImageStatus), default=ImageStatus.new, server_default=ImageStatus.new.value
    )
    error: Mapped[str | None] = mapped_column(Text)

    item: Mapped[Item] = relationship(back_populates="images")


class SlugHistory(Base):
    __tablename__ = "slug_history"

    id: Mapped[int] = mapped_column(primary_key=True)
    item_id: Mapped[int] = mapped_column(ForeignKey("items.id", ondelete="CASCADE"), index=True)
    slug: Mapped[str] = mapped_column(String(200), index=True)
    # Set when this row records a merged-away item: its old id still resolves to item_id.
    old_item_id: Mapped[int | None] = mapped_column(Integer, index=True)


class Job(Base):
    __tablename__ = "jobs"

    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[JobKind] = mapped_column(_enum(JobKind))
    target_id: Mapped[int] = mapped_column(Integer)
    status: Mapped[JobStatus] = mapped_column(
        _enum(JobStatus), default=JobStatus.queued, server_default=JobStatus.queued.value
    )
    attempts: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    run_after: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    last_error: Mapped[str | None] = mapped_column(Text)
    locked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class SyncState(Base):
    """Singleton row (id = 1)."""

    __tablename__ = "sync_state"

    id: Mapped[int] = mapped_column(primary_key=True, default=1)
    last_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_new_item_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(Text)
    sync_requested: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")


class DeletedAsset(Base):
    """Immich assets whose item the owner deleted: sync never imports them again."""

    __tablename__ = "deleted_assets"

    immich_asset_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    deleted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
