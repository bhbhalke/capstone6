from collections.abc import Iterator
from datetime import datetime, timezone
from pathlib import Path

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from app.db.database import Base
from app.db.models import AlertRow, DeviceRow
from scripts.seed_demo_alerts import cleanup_demo_alerts, seed_demo_alerts


@pytest.fixture
def session_factory(tmp_path: Path) -> Iterator[sessionmaker[Session]]:
	engine = create_engine(
		f"sqlite:///{tmp_path / 'demo-alerts-test.db'}",
		connect_args={"check_same_thread": False},
	)
	Base.metadata.create_all(engine)
	factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)
	with factory() as session:
		session.add_all(
			[
				DeviceRow(
					device_id="RTR-106",
					name="Evidence Router",
					device_type="router",
					ip_address="192.0.2.10",
					status="online",
				),
				DeviceRow(
					device_id="RTR-SWAGGER-106",
					name="Swagger Evidence Router",
					device_type="router",
					ip_address="192.0.2.11",
					status="online",
				),
			]
		)
		session.add(
			AlertRow(
				device_id="RTR-106",
				message="Existing user alert; preserve this row.",
				timestamp=datetime(2026, 12, 2, tzinfo=timezone.utc),
			)
		)
		session.commit()
	try:
		yield factory
	finally:
		engine.dispose()


def test_demo_alert_seed_is_repeatable_and_cleanup_is_scoped(
	session_factory: sessionmaker[Session],
) -> None:
	with session_factory() as session:
		assert seed_demo_alerts(session) == (4, 0)
		session.commit()

	with session_factory() as session:
		assert seed_demo_alerts(session) == (0, 4)
		session.commit()

	with session_factory() as session:
		rows = session.scalars(select(AlertRow).order_by(AlertRow.id)).all()
		assert len(rows) == 5
		assert sum(row.message.startswith("[DEMO-HANDSON7:") for row in rows) == 4
		assert len(
			{
				row.device_id
				for row in rows
				if row.message.startswith("[DEMO-HANDSON7:")
			}
		) == 2
		assert [
			row.device_id
			for row in rows
			if row.message.startswith("[DEMO-HANDSON7:")
		].count("RTR-106") == 3

	with session_factory() as session:
		assert cleanup_demo_alerts(session) == 4
		session.commit()

	with session_factory() as session:
		rows = session.scalars(select(AlertRow)).all()
		assert len(rows) == 1
		assert rows[0].message == "Existing user alert; preserve this row."
		assert session.get(DeviceRow, "RTR-106") is not None
		assert session.get(DeviceRow, "RTR-SWAGGER-106") is not None


def test_demo_alert_seed_stops_when_a_referenced_device_is_missing(
	session_factory: sessionmaker[Session],
) -> None:
	with session_factory() as session:
		session.delete(session.get(DeviceRow, "RTR-SWAGGER-106"))
		session.commit()

	with session_factory() as session:
		with pytest.raises(ValueError, match="Demo alerts require existing devices"):
			seed_demo_alerts(session)
		assert session.scalars(select(AlertRow)).all() == [
			session.scalar(select(AlertRow))
		]