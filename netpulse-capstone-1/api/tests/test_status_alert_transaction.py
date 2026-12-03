import pytest
from sqlalchemy import select

import app.db.database as database
from app.db.models import AlertRow, DeviceRow
from app.models import DeviceCreate
from app.repositories.sqlalchemy_device_repository import SQLAlchemyDeviceRepository
from app.services.device_service import DeviceService


def test_offline_status_and_alert_roll_back_in_same_unit_of_work(
    test_session_factory, monkeypatch
) -> None:
    with test_session_factory() as setup_session:
        device = SQLAlchemyDeviceRepository(setup_session).add_device(
            DeviceCreate(
                name="router",
                device_type="router",
                ip_address="192.0.2.1",
            )
        )
        setup_session.commit()

    monkeypatch.setattr(database, "SessionLocal", test_session_factory)
    session_dependency = database.get_session()
    session = next(session_dependency)
    service = DeviceService(SQLAlchemyDeviceRepository(session))

    changed = service.update_status(device.device_id, "offline")
    assert changed.status == "offline"
    assert session.scalar(
        select(DeviceRow.status).where(DeviceRow.device_id == device.device_id)
    ) == "offline"
    assert len(session.scalars(select(AlertRow)).all()) == 1

    with pytest.raises(RuntimeError, match="injected failure before commit"):
        session_dependency.throw(RuntimeError("injected failure before commit"))

    with test_session_factory() as verification_session:
        persisted_status = verification_session.scalar(
            select(DeviceRow.status).where(DeviceRow.device_id == device.device_id)
        )
        persisted_alerts = verification_session.scalars(select(AlertRow)).all()

    assert persisted_status == "online"
    assert persisted_alerts == []