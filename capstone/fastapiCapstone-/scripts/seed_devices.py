from ipaddress import IPv4Address
from pathlib import Path
import sys
from uuid import NAMESPACE_URL, uuid5

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
	sys.path.insert(0, str(PROJECT_ROOT))

from app.db.database import Base, SessionLocal, engine
from app.db.models import DeviceRow
from app.models import DeviceCreate
from app.repositories.sqlalchemy_device_repository import SQLAlchemyDeviceRepository
from app.services.device_service import DeviceService


DEVICE_DETAILS = (
	("Cisco-Core-Router-01", "router", "192.168.60.11", "online"),
	("Branch-Router-02", "router", "192.168.60.12", "offline"),
	("Office-Router-03", "router", "192.168.60.13", "online"),
	("Edge-Router-04", "router", "192.168.60.14", "online"),
	("Lab-Router-05", "router", "192.168.60.15", "offline"),
	("Cisco-Edge-Switch-01", "switch", "10.20.60.21", "online"),
	("Floor-Switch-02", "switch", "10.20.60.22", "online"),
	("Branch-Switch-03", "switch", "10.20.60.23", "offline"),
	("Lab-Switch-04", "switch", "10.20.60.24", "online"),
	("Access-Switch-05", "switch", "10.20.60.25", "online"),
	("App-Server-01", "server", "172.16.60.31", "online"),
	("Database-Server-02", "server", "172.16.60.32", "online"),
	("Backup-Server-03", "server", "172.16.60.33", "offline"),
	("File-Server-04", "server", "172.16.60.34", "online"),
	("Monitoring-Server-05", "server", "172.16.60.35", "online"),
)


def demo_devices() -> tuple[DeviceCreate, ...]:
	return tuple(
		DeviceCreate(
			device_id=str(uuid5(NAMESPACE_URL, f"netpulse-demo-device:{name}")),
			name=name,
			device_type=device_type,
			ip_address=IPv4Address(ip_address),
			status=status,
		)
		for name, device_type, ip_address, status in DEVICE_DETAILS
	)


def seed_devices(session: Session) -> tuple[int, int]:
	service = DeviceService(SQLAlchemyDeviceRepository(session))
	inserted = 0
	skipped = 0
	seen_ids: set[str] = set()
	seen_names: set[str] = set()
	seen_ips: set[str] = set()

	for device in demo_devices():
		ip_address = str(device.ip_address)
		existing_id = session.scalar(
			select(DeviceRow.device_id)
			.where(
				or_(
					DeviceRow.device_id == device.device_id,
					DeviceRow.name == device.name,
					DeviceRow.ip_address == ip_address,
				)
			)
			.limit(1)
		)
		if (
			existing_id is not None
			or device.device_id in seen_ids
			or device.name in seen_names
			or ip_address in seen_ips
		):
			skipped += 1
			continue

		service.register(device)
		seen_ids.add(device.device_id)
		seen_names.add(device.name)
		seen_ips.add(ip_address)
		inserted += 1

	return inserted, skipped


def main() -> None:
	Base.metadata.create_all(bind=engine)
	with SessionLocal() as session:
		try:
			inserted, skipped = seed_devices(session)
			session.commit()
		except Exception:
			session.rollback()
			raise

	print(f"Inserted {inserted} demo devices; skipped {skipped} existing devices.")


if __name__ == "__main__":
	main()