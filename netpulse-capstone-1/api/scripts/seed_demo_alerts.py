from __future__ import annotations

import argparse
from datetime import datetime, timezone

from sqlalchemy import delete, select

from app.db.database import DATABASE_PATH, SessionLocal
from app.db.models import AlertRow, DeviceRow


DEMO_PREFIX = "DEMO:H7:"
BACKUP_PATH = DATABASE_PATH.with_name("netpulse.db.pre-h7-20261203.bak")
DEMO_ALERTS = (
    ("Branch-Router-02", "DEMO:H7: Branch router packet loss detected"),
    ("Branch-Router-02", "DEMO:H7: Branch router remains unreachable"),
    ("Backup-Server-03", "DEMO:H7: Backup server missed its health check"),
    ("Branch-Switch-03", "DEMO:H7: Branch switch port errors detected"),
)


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed or remove Hands-on 7 demo alerts.")
    parser.add_argument(
        "--remove-demo",
        action="store_true",
        help="Remove only alerts whose message starts with DEMO:H7:.",
    )
    args = parser.parse_args()

    if not BACKUP_PATH.is_file():
        raise SystemExit(
            f"Database backup is required before changes: {BACKUP_PATH}"
        )

    with SessionLocal() as session:
        if args.remove_demo:
            result = session.execute(
                delete(AlertRow).where(AlertRow.message.startswith(DEMO_PREFIX))
            )
            session.commit()
            print(f"Removed demo alerts: {result.rowcount or 0}")
            return

        existing_messages = set(
            session.scalars(
                select(AlertRow.message).where(AlertRow.message.startswith(DEMO_PREFIX))
            ).all()
        )
        required_names = {name for name, _ in DEMO_ALERTS}
        devices = session.scalars(
            select(DeviceRow).where(DeviceRow.name.in_(required_names))
        ).all()
        devices_by_name: dict[str, list[DeviceRow]] = {}
        for device in devices:
            devices_by_name.setdefault(device.name, []).append(device)

        missing_or_ambiguous = [
            name for name in sorted(required_names) if len(devices_by_name.get(name, [])) != 1
        ]
        if missing_or_ambiguous:
            raise SystemExit(
                "Expected exactly one existing device for each demo target; check: "
                + ", ".join(missing_or_ambiguous)
            )

        timestamp = datetime.now(timezone.utc)
        inserted = 0
        skipped = 0
        for name, message in DEMO_ALERTS:
            if message in existing_messages:
                skipped += 1
                continue
            session.add(
                AlertRow(
                    device_id=devices_by_name[name][0].device_id,
                    message=message,
                    timestamp=timestamp,
                )
            )
            inserted += 1
        session.commit()
        print(f"Inserted: {inserted}; skipped: {skipped}")
        for row in session.scalars(
            select(AlertRow).where(AlertRow.message.startswith(DEMO_PREFIX)).order_by(AlertRow.id)
        ):
            print(f"Alert ID: {row.id}; device ID: {row.device_id}; message: {row.message}")


if __name__ == "__main__":
    main()
