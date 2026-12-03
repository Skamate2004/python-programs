from datetime import timezone
from uuid import UUID, uuid4

from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.orm import Session

from app.db.models import AlertRow, DeviceRow
from app.models import AlertResponse, DeviceCreate, DeviceResponse, DeviceStatus


class SQLAlchemyDeviceRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add_device(self, details: DeviceCreate | DeviceResponse) -> DeviceResponse:
        if isinstance(details, DeviceResponse):
            device = details.model_copy(deep=True)
        else:
            device = DeviceResponse(device_id=uuid4(), **details.model_dump())

        row = DeviceRow(**device.model_dump())
        self._session.add(row)
        self._session.flush()
        return device

    def list_devices(self) -> list[DeviceResponse]:
        rows = self._session.scalars(select(DeviceRow)).all()
        return [self._device_response(row) for row in rows]

    def get_device(self, device_id: UUID) -> DeviceResponse | None:
        row = self._session.scalar(
            select(DeviceRow).where(DeviceRow.device_id == device_id)
        )
        return self._device_response(row) if row is not None else None

    def update_status(
        self, device_id: UUID, status: DeviceStatus
    ) -> DeviceResponse | None:
        row = self._session.scalar(
            select(DeviceRow).where(DeviceRow.device_id == device_id)
        )
        if row is None:
            return None

        row.status = status
        self._session.flush()
        return self._device_response(row)

    def save_alert(self, alert: AlertResponse) -> AlertResponse:
        row = AlertRow(
            device_id=alert.device_id,
            message=alert.message,
            timestamp=alert.timestamp,
        )
        self._session.add(row)
        self._session.flush()
        return alert.model_copy(deep=True)

    def list_alerts(self) -> list[AlertResponse]:
        rows = self._session.scalars(select(AlertRow).order_by(AlertRow.id)).all()
        return [self._alert_response(row) for row in rows]

    def analytics(self) -> dict[str, object]:
        totals = self._session.execute(
            select(
                func.count(DeviceRow.device_id),
                func.coalesce(
                    func.sum(case((DeviceRow.status == "online", 1), else_=0)), 0
                ),
                func.coalesce(
                    func.sum(case((DeviceRow.status == "offline", 1), else_=0)), 0
                ),
            )
        ).one()

        grouped_rows = self._session.execute(
            select(DeviceRow.device_type, DeviceRow.status, func.count())
            .where(
                and_(
                    DeviceRow.device_type.in_(("router", "switch", "server")),
                    or_(DeviceRow.status == "online", DeviceRow.status == "offline"),
                )
            )
            .group_by(DeviceRow.device_type, DeviceRow.status)
        ).all()
        grouped_counts = {
            device_type: {"online": 0, "offline": 0}
            for device_type in ("router", "switch", "server")
        }
        for device_type, device_status, count in grouped_rows:
            grouped_counts[device_type][device_status] = count
        device_types = [
            {
                "device_type": device_type,
                "online": counts["online"],
                "offline": counts["offline"],
                "total": counts["online"] + counts["offline"],
            }
            for device_type, counts in grouped_counts.items()
        ]

        alert_counts = self._session.execute(
            select(
                DeviceRow.device_id,
                DeviceRow.name,
                func.count(AlertRow.id).label("alert_count"),
            )
            .outerjoin(AlertRow, AlertRow.device_id == DeviceRow.device_id)
            .group_by(DeviceRow.device_id, DeviceRow.name)
            .order_by(DeviceRow.name, DeviceRow.device_id)
        ).all()
        repeated_alerts = self._session.execute(
            select(
                DeviceRow.device_id,
                DeviceRow.name,
                func.count(AlertRow.id).label("alert_count"),
            )
            .join(AlertRow, AlertRow.device_id == DeviceRow.device_id)
            .group_by(DeviceRow.device_id, DeviceRow.name)
            .having(func.count(AlertRow.id) > 1)
            .order_by(func.count(AlertRow.id).desc(), DeviceRow.name)
        ).all()

        latest_alert_ids = (
            select(AlertRow.id)
            .order_by(AlertRow.timestamp.desc(), AlertRow.id.desc())
            .limit(5)
            .subquery()
        )
        latest_alerts = self._session.execute(
            select(
                AlertRow.id,
                AlertRow.device_id,
                DeviceRow.name,
                AlertRow.message,
                AlertRow.timestamp,
            )
            .join(latest_alert_ids, latest_alert_ids.c.id == AlertRow.id)
            .join(DeviceRow, DeviceRow.device_id == AlertRow.device_id)
            .order_by(AlertRow.timestamp.desc(), AlertRow.id.desc())
        ).all()

        def alert_count_record(row) -> dict[str, object]:
            return {
                "device_id": row.device_id,
                "device_name": row.name,
                "alert_count": row.alert_count,
            }

        return {
            "total_devices": totals[0],
            "online_devices": totals[1],
            "offline_devices": totals[2],
            "device_types": device_types,
            "total_alerts": self._session.scalar(
                select(func.count(AlertRow.id))
            ),
            "alert_counts_by_device": [alert_count_record(row) for row in alert_counts],
            "repeated_alert_devices": [
                alert_count_record(row) for row in repeated_alerts
            ],
            "latest_alerts": [
                {
                    "id": row.id,
                    "device_id": row.device_id,
                    "device_name": row.name,
                    "message": row.message,
                    "timestamp": (
                        row.timestamp.replace(tzinfo=timezone.utc)
                        if row.timestamp.tzinfo is None
                        else row.timestamp
                    ),
                }
                for row in latest_alerts
            ],
        }

    def delete_device(self, device_id: UUID) -> bool:
        row = self._session.scalar(
            select(DeviceRow).where(DeviceRow.device_id == device_id)
        )
        if row is None:
            return False

        self._session.delete(row)
        self._session.flush()
        return True

    @staticmethod
    def _device_response(row: DeviceRow) -> DeviceResponse:
        return DeviceResponse(
            device_id=row.device_id,
            name=row.name,
            device_type=row.device_type,
            ip_address=row.ip_address,
            status=row.status,
        )

    @staticmethod
    def _alert_response(row: AlertRow) -> AlertResponse:
        timestamp = row.timestamp
        if timestamp.tzinfo is None:
            timestamp = timestamp.replace(tzinfo=timezone.utc)
        return AlertResponse(
            device_id=row.device_id,
            message=row.message,
            timestamp=timestamp,
        )