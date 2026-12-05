import os

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+psycopg://rychi:rychi-dev@127.0.0.1:55432/rychi_test"
)

_db_name = make_url(TEST_DATABASE_URL).database or ""
if not _db_name.endswith("_test"):
    pytest.exit(f"Refusing to run: TEST_DATABASE_URL database {_db_name!r} must end with '_test'", returncode=2)

# Make the app itself point at the test DB too.
os.environ["DATABASE_URL"] = TEST_DATABASE_URL

from app.models import Base  # noqa: E402


@pytest.fixture(scope="session")
def engine():
    engine = create_engine(TEST_DATABASE_URL)
    # Fresh schema per session, built by the real migration.
    Base.metadata.drop_all(engine)
    with engine.begin() as conn:
        conn.exec_driver_sql("DROP TABLE IF EXISTS alembic_version")
    cfg = Config(os.path.join(os.path.dirname(__file__), "..", "alembic.ini"))
    cfg.set_main_option("script_location", os.path.join(os.path.dirname(__file__), "..", "alembic"))
    os.environ["ALEMBIC_URL"] = TEST_DATABASE_URL
    command.upgrade(cfg, "head")
    yield engine
    engine.dispose()


@pytest.fixture
def session(engine):
    """Session wrapped in an outer transaction that is rolled back after each test."""
    connection = engine.connect()
    transaction = connection.begin()
    session = Session(bind=connection, join_transaction_mode="create_savepoint")
    yield session
    session.close()
    transaction.rollback()
    connection.close()


@pytest.fixture
def llama_env(monkeypatch):
    """Point the app at a fake llama-swap; returns the base URL. Resets cached settings and model."""
    from app.ai import llama_swap
    from app.config import get_settings

    monkeypatch.setenv("LLAMA_SWAP_URL", "http://llama.test")
    monkeypatch.setenv("LLAMA_SWAP_MODEL", "test-model")
    monkeypatch.delenv("LLAMA_SWAP_VISION_MODEL", raising=False)
    get_settings.cache_clear()
    monkeypatch.setattr(llama_swap, "_cached_model", None)
    yield "http://llama.test/v1"
    get_settings.cache_clear()
