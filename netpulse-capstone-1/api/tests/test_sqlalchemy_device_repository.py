from datetime import datetime, timezone
from uuid import uuid4

from app.models import AlertResponse, DeviceCreate, DeviceResponse
from app.repositories.sqlalchemy_device_repository import SQLAlchemyDeviceRepository


def test_sqlalchemy_repository_implements_existing_device_contract(
    test_session_factory,
) -> None:
    with test_session_factory() as session:
        repository = SQLAlchemyDeviceRepository(session)
        created = repository.add_device(
            DeviceCreate(
                name="router",
                device_type="router",
                ip_address="192.0.2.1",
            )
        )
        assert repository.get_device(created.device_id) == created
        assert repository.list_devices() == [created]

        supplied = DeviceResponse(
            device_id=uuid4(),
            name="server",
            device_type="server",
            ip_address="192.0.2.2",
        )
        assert repository.add_device(supplied) == supplied
        updated = repository.update_status(created.device_id, "offline")
        assert updated is not None
        assert updated.status == "offline"
        assert repository.update_status(uuid4(), "offline") is None

        alert = AlertResponse(
            device_id=created.device_id,
            message="Device went offline",
            timestamp=datetime.now(timezone.utc),
        )
        repository.save_alert(alert)
        assert repository.list_alerts() == [alert]

        assert repository.delete_device(created.device_id) is True
        assert repository.get_device(created.device_id) is None
        assert repository.delete_device(created.device_id) is False
        session.commit()

    with test_session_factory() as verification_session:
        repository = SQLAlchemyDeviceRepository(verification_session)
        assert repository.get_device(supplied.device_id) == supplied
        assert repository.get_device(created.device_id) is None
        assert repository.list_alerts() == [alert]