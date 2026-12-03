from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.db.database import Base
from app.db.models import DeviceRow


def main() -> None:
    with TemporaryDirectory(prefix="netpulse-crud-demo-") as temporary_directory:
        database_path = Path(temporary_directory) / "crud-demo.db"
        engine = create_engine(
            f"sqlite:///{database_path}",
            connect_args={"check_same_thread": False},
        )
        try:
            Base.metadata.create_all(bind=engine)
            with Session(engine) as session:
                device = DeviceRow(
                    device_id=uuid4(),
                    name="temporary-demo-router",
                    device_type="router",
                    ip_address="192.0.2.250",
                    status="online",
                )
                session.add(device)
                session.commit()
                print(f"Create: added {device.name} to a temporary SQLite database.")

                stored_device = session.scalar(
                    select(DeviceRow).where(DeviceRow.device_id == device.device_id)
                )
                print(f"Read: found {stored_device.name} ({stored_device.device_id}).")

                stored_device.status = "offline"
                session.commit()
                print(f"Update: changed {stored_device.name} status to offline.")

                session.delete(stored_device)
                session.commit()
                print(f"Delete: removed {device.device_id} with session.delete().")
        finally:
            engine.dispose()


if __name__ == "__main__":
    main()