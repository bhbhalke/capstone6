from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from app.db.database import Base
from app.db.models import DeviceRow
from scripts import seed_devices


@pytest.fixture
def session_factory(
	tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[sessionmaker[Session]]:
	engine = create_engine(f"sqlite:///{tmp_path / 'seed-test.db'}")
	Base.metadata.create_all(engine)
	factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)
	monkeypatch.setattr(seed_devices, "SessionLocal", factory)
	yield factory
	engine.dispose()


def test_seed_is_repeatable_and_inserts_fifteen_devices(
	session_factory: sessionmaker[Session],
) -> None:
	expected = {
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
	}

	with session_factory() as session:
		assert seed_devices.seed_devices(session) == (15, 0)
		session.commit()

	with session_factory() as session:
		rows = session.scalars(select(DeviceRow)).all()
		assert len(rows) == 15
		assert {
			(row.name, row.device_type, row.ip_address, row.status) for row in rows
		} == expected
		assert sum(row.status == "online" for row in rows) == 11
		assert sum(row.status == "offline" for row in rows) == 4
		assert seed_devices.seed_devices(session) == (0, 15)
		session.commit()

	with session_factory() as session:
		assert len(session.scalars(select(DeviceRow)).all()) == 15


def test_seed_skips_matching_unrelated_record_without_overwriting_it(
	session_factory: sessionmaker[Session],
) -> None:
	with session_factory() as session:
		existing = DeviceRow(
			device_id="unrelated-device",
			name="Cisco-Core-Router-01",
			device_type="router",
			ip_address="198.51.100.10",
			status="offline",
		)
		session.add(existing)
		session.commit()

	with session_factory() as session:
		assert seed_devices.seed_devices(session) == (14, 1)
		session.commit()

	with session_factory() as session:
		existing = session.get(DeviceRow, "unrelated-device")
		assert existing is not None
		assert existing.name == "Cisco-Core-Router-01"
		assert existing.ip_address == "198.51.100.10"
		assert existing.status == "offline"
		assert len(session.scalars(select(DeviceRow)).all()) == 15