import argparse
from datetime import datetime, timezone
from pathlib import Path
import sys

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
	sys.path.insert(0, str(PROJECT_ROOT))

from app.db.database import Base, SessionLocal, engine
from app.db.models import AlertRow, DeviceRow


DEMO_MESSAGE_PREFIX = "[DEMO-HANDSON7:"
DEMO_ALERTS = (
	(
		"RTR-106",
		"[DEMO-HANDSON7:ALERT-01] Packet loss exceeded the warning threshold.",
		datetime(2026, 12, 3, 8, 0, tzinfo=timezone.utc),
	),
	(
		"RTR-106",
		"[DEMO-HANDSON7:ALERT-02] Uplink latency is above the normal range.",
		datetime(2026, 12, 3, 8, 15, tzinfo=timezone.utc),
	),
	(
		"RTR-106",
		"[DEMO-HANDSON7:ALERT-03] Packet loss remains above the warning threshold.",
		datetime(2026, 12, 3, 8, 30, tzinfo=timezone.utc),
	),
	(
		"RTR-SWAGGER-106",
		"[DEMO-HANDSON7:ALERT-04] Interface utilization reached the review threshold.",
		datetime(2026, 12, 3, 8, 45, tzinfo=timezone.utc),
	),
)


def seed_demo_alerts(session: Session) -> tuple[int, int]:
	required_device_ids = {device_id for device_id, _, _ in DEMO_ALERTS}
	existing_device_ids = set(
		session.scalars(
			select(DeviceRow.device_id).where(
				DeviceRow.device_id.in_(required_device_ids)
			)
		).all()
	)
	missing_device_ids = required_device_ids - existing_device_ids
	if missing_device_ids:
		missing = ", ".join(sorted(missing_device_ids))
		raise ValueError(f"Demo alerts require existing devices: {missing}")

	demo_messages = [message for _, message, _ in DEMO_ALERTS]
	existing_messages = set(
		session.scalars(
			select(AlertRow.message).where(AlertRow.message.in_(demo_messages))
		).all()
	)
	inserted = 0
	skipped = 0
	for device_id, message, timestamp in DEMO_ALERTS:
		if message in existing_messages:
			skipped += 1
			continue
		session.add(
			AlertRow(
				device_id=device_id,
				message=message,
				timestamp=timestamp,
			)
		)
		inserted += 1

	session.flush()
	return inserted, skipped


def cleanup_demo_alerts(session: Session) -> int:
	result = session.execute(
		delete(AlertRow).where(AlertRow.message.like(f"{DEMO_MESSAGE_PREFIX}%"))
	)
	return int(result.rowcount or 0)


def main() -> None:
	parser = argparse.ArgumentParser(description="Seed or remove NetPulse demo alerts.")
	parser.add_argument(
		"--cleanup",
		action="store_true",
		help="delete only alerts marked with the Hands-on 7 demo prefix",
	)
	args = parser.parse_args()

	Base.metadata.create_all(bind=engine)
	for index in AlertRow.__table__.indexes:
		index.create(bind=engine, checkfirst=True)
	with SessionLocal() as session:
		try:
			if args.cleanup:
				removed = cleanup_demo_alerts(session)
				session.commit()
				print(f"Removed {removed} Hands-on 7 demo alerts.")
			else:
				inserted, skipped = seed_demo_alerts(session)
				session.commit()
				print(
					f"Inserted {inserted} demo alerts; skipped {skipped} existing demo alerts."
				)
		except Exception:
			session.rollback()
			raise


if __name__ == "__main__":
	main()