from collections.abc import Iterator
from datetime import datetime, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app import main as main_module
from app.db.database import Base, get_session
from app.db.models import AlertRow, DeviceRow


@pytest.fixture
def session_factory(tmp_path: Path) -> Iterator[sessionmaker[Session]]:
	engine = create_engine(
		f"sqlite:///{tmp_path / 'analytics-test.db'}",
		connect_args={"check_same_thread": False},
	)
	Base.metadata.create_all(engine)
	factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)
	yield factory
	engine.dispose()


@pytest.fixture
def client(
	session_factory: sessionmaker[Session],
	monkeypatch: pytest.MonkeyPatch,
) -> Iterator[TestClient]:
	engine = session_factory.kw["bind"]
	monkeypatch.setattr(main_module, "engine", engine)

	def override_get_session() -> Iterator[Session]:
		with session_factory() as session:
			yield session
			session.commit()

	main_module.app.dependency_overrides[get_session] = override_get_session
	try:
		with TestClient(main_module.app) as test_client:
			yield test_client
	finally:
		main_module.app.dependency_overrides.pop(get_session, None)


def test_analytics_endpoint_handles_empty_database(client: TestClient) -> None:
	response = client.get("/analytics/devices")

	assert response.status_code == 200
	assert response.json() == {
		"total_devices": 0,
		"online_count": 0,
		"offline_count": 0,
		"by_device_type": [
			{
				"device_type": "router",
				"online_count": 0,
				"offline_count": 0,
				"total_count": 0,
			},
			{
				"device_type": "switch",
				"online_count": 0,
				"offline_count": 0,
				"total_count": 0,
			},
			{
				"device_type": "server",
				"online_count": 0,
				"offline_count": 0,
				"total_count": 0,
			},
		],
		"total_alerts": 0,
		"alerts_per_device": [],
		"repeated_alert_devices": [],
		"latest_alerts": [],
	}


def test_analytics_endpoint_groups_joins_and_orders_alerts(
	client: TestClient,
	session_factory: sessionmaker[Session],
) -> None:
	with session_factory() as session:
		session.add_all(
			[
				DeviceRow(
					device_id="RTR-ANALYTICS",
					name="Analytics Router",
					device_type="router",
					ip_address="192.0.2.1",
					status="online",
				),
				DeviceRow(
					device_id="SWT-ANALYTICS",
					name="Analytics Switch",
					device_type="switch",
					ip_address="192.0.2.2",
					status="offline",
				),
				DeviceRow(
					device_id="SRV-ANALYTICS",
					name="Analytics Server",
					device_type="server",
					ip_address="192.0.2.3",
					status="online",
				),
				DeviceRow(
					device_id="RTR-NO-ALERT",
					name="Quiet Router",
					device_type="router",
					ip_address="192.0.2.4",
					status="offline",
				),
			]
		)
		session.add_all(
			[
				AlertRow(
					device_id="RTR-ANALYTICS",
					message="router alert one",
					timestamp=datetime(2026, 1, 1, tzinfo=timezone.utc),
				),
				AlertRow(
					device_id="RTR-ANALYTICS",
					message="router alert latest",
					timestamp=datetime(2026, 1, 3, tzinfo=timezone.utc),
				),
				AlertRow(
					device_id="SWT-ANALYTICS",
					message="switch alert",
					timestamp=datetime(2026, 1, 2, tzinfo=timezone.utc),
				),
			]
		)
		session.commit()

	response = client.get(
		"/analytics/devices", headers={"X-Request-ID": "analytics-check-701"}
	)
	assert response.status_code == 200
	assert response.headers["X-Request-ID"] == "analytics-check-701"
	analytics = response.json()
	assert analytics["total_devices"] == 4
	assert analytics["online_count"] == 2
	assert analytics["offline_count"] == 2
	assert analytics["by_device_type"] == [
		{"device_type": "router", "online_count": 1, "offline_count": 1, "total_count": 2},
		{"device_type": "switch", "online_count": 0, "offline_count": 1, "total_count": 1},
		{"device_type": "server", "online_count": 1, "offline_count": 0, "total_count": 1},
	]
	assert analytics["total_alerts"] == 3
	assert analytics["alerts_per_device"] == [
		{"device_id": "RTR-ANALYTICS", "device_name": "Analytics Router", "alert_count": 2},
		{"device_id": "SWT-ANALYTICS", "device_name": "Analytics Switch", "alert_count": 1},
		{"device_id": "RTR-NO-ALERT", "device_name": "Quiet Router", "alert_count": 0},
		{"device_id": "SRV-ANALYTICS", "device_name": "Analytics Server", "alert_count": 0},
	]
	assert analytics["repeated_alert_devices"] == [
		{"device_id": "RTR-ANALYTICS", "device_name": "Analytics Router", "alert_count": 2}
	]
	assert [alert["message"] for alert in analytics["latest_alerts"]] == [
		"router alert latest",
		"switch alert",
	]