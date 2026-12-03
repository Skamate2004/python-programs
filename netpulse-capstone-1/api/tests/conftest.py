import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import app.db.database as database
from app.db.models import AlertRow, DeviceRow


@pytest.fixture
def test_session_factory(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'test-netpulse.db'}",
        connect_args={"check_same_thread": False},
    )
    database.Base.metadata.create_all(bind=engine)
    factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    try:
        yield factory
    finally:
        engine.dispose()