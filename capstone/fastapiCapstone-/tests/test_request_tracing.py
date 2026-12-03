import json
import logging
import re
from collections.abc import Iterator
from datetime import datetime
from io import StringIO
from pathlib import Path

import pytest
import structlog
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app import main as main_module
from app.db.database import Base, get_session
from app.dependencies import get_device_service
from app.logging_config import configure_logging
from app.routes.devices import DEFAULT_PAGE_SIZE


@pytest.fixture
def json_log_stream() -> Iterator[StringIO]:
	configure_logging()
	app_logger = logging.getLogger("app")
	handler = next(
		handler
		for handler in app_logger.handlers
		if getattr(handler, "_netpulse_json_handler", False)
	)
	original_stream = handler.stream
	stream = StringIO()
	handler.setStream(stream)
	try:
		yield stream
	finally:
		handler.setStream(original_stream)


@pytest.fixture
def client(
	tmp_path: Path,
	monkeypatch: pytest.MonkeyPatch,
	json_log_stream: StringIO,
) -> Iterator[TestClient]:
	test_engine = create_engine(
		f"sqlite:///{tmp_path / 'request-tracing.db'}",
		connect_args={"check_same_thread": False},
	)
	test_session_factory = sessionmaker(
		bind=test_engine, autoflush=False, autocommit=False
	)
	monkeypatch.setattr(main_module, "engine", test_engine)

	def override_get_session() -> Iterator[Session]:
		session = test_session_factory()
		try:
			yield session
			session.commit()
		except Exception:
			session.rollback()
			raise
		finally:
			session.close()

	main_module.app.dependency_overrides[get_session] = override_get_session
	try:
		with TestClient(main_module.app, raise_server_exceptions=False) as test_client:
			yield test_client
	finally:
		main_module.app.dependency_overrides.clear()
		test_engine.dispose()


def json_events(output: str) -> list[dict[str, object]]:
	events = []
	for line in output.splitlines():
		try:
			events.append(json.loads(line))
		except json.JSONDecodeError:
			continue
	return events


def test_request_ids_are_generated_accepted_and_validated(client: TestClient) -> None:
	generated_response = client.get("/health")
	generated_id = generated_response.headers["X-Request-ID"]
	assert re.fullmatch(r"[A-Za-z0-9_-]{1,64}", generated_id)

	supplied_response = client.get(
		"/health", headers={"X-Request-ID": "lab-trace-101"}
	)
	assert supplied_response.headers["X-Request-ID"] == "lab-trace-101"

	invalid_response = client.get(
		"/health", headers={"X-Request-ID": "not a safe id"}
	)
	invalid_replacement = invalid_response.headers["X-Request-ID"]
	assert re.fullmatch(r"[A-Za-z0-9_-]{1,64}", invalid_replacement)
	assert invalid_replacement != "not a safe id"


def test_device_events_share_request_id_and_offline_alert_is_not_duplicated(
	client: TestClient, json_log_stream: StringIO
) -> None:
	device = {
		"device_id": "RTR-TRACE-201",
		"name": "Trace test router",
		"device_type": "router",
		"ip_address": "192.168.10.41",
		"status": "online",
	}
	request_id = "lab-trace-201"

	registered = client.post(
		"/devices", json=device, headers={"X-Request-ID": request_id}
	)
	assert registered.status_code == 201
	assert registered.headers["X-Request-ID"] == request_id

	for _ in range(2):
		updated = client.patch(
			f"/devices/{device['device_id']}/status",
			json={"status": "offline"},
			headers={"X-Request-ID": request_id},
		)
		assert updated.status_code == 200
		assert updated.headers["X-Request-ID"] == request_id

	alerts = client.get("/alerts", headers={"X-Request-ID": request_id})
	assert alerts.status_code == 200
	assert len(alerts.json()) == 1
	assert alerts.json()[0]["device_id"] == device["device_id"]

	events = [
		event
		for event in json_events(json_log_stream.getvalue())
		if event.get("request_id") == request_id
	]
	for event_name in (
		"device_registration_requested",
		"device_registered",
		"device_status_changed",
		"offline_alert_created",
		"request_completed",
	):
		assert any(event.get("event") == event_name for event in events)

	assert sum(event.get("event") == "device_status_changed" for event in events) == 1
	assert sum(event.get("event") == "offline_alert_created" for event in events) == 1
	assert all(event.get("device_id") == device["device_id"] for event in events if "device_id" in event)
	assert any(
		event.get("event") == "request_completed"
		and event.get("method") == "PATCH"
		and event.get("path") == "/devices/{device_id}/status"
		and event.get("status_code") == 200
		and isinstance(event.get("duration_ms"), (int, float))
		for event in events
	)
	for event in events:
		assert event["level"] in {"info", "warning", "error"}
		datetime.fromisoformat(str(event["timestamp"]).replace("Z", "+00:00"))


def test_handled_errors_keep_status_codes_and_log_one_safe_warning(
	client: TestClient, json_log_stream: StringIO
) -> None:
	missing = client.get(
		"/devices/unknown-404", headers={"X-Request-ID": "lab-trace-301"}
	)
	assert missing.status_code == 404
	assert missing.json() == {"detail": "Device 'unknown-404' was not found"}
	assert missing.headers["X-Request-ID"] == "lab-trace-301"

	device = {
		"device_id": "RTR-DUPLICATE-301",
		"name": "Duplicate test router",
		"device_type": "router",
		"ip_address": "192.168.10.42",
		"status": "online",
	}
	assert client.post("/devices", json=device).status_code == 201
	duplicate = client.post("/devices", json=device)
	assert duplicate.status_code == 409
	assert duplicate.json() == {
		"detail": "Device 'RTR-DUPLICATE-301' already exists"
	}

	invalid = client.post("/devices", json={**device, "ip_address": "not-an-ip"})
	assert invalid.status_code == 422
	assert re.fullmatch(r"[A-Za-z0-9_-]{1,64}", invalid.headers["X-Request-ID"])

	output = json_log_stream.getvalue()
	events = json_events(output)
	missing_warnings = [
		event
		for event in events
		if event.get("level") == "warning"
		and event.get("device_id") == "unknown-404"
	]
	assert len(missing_warnings) == 1
	assert missing_warnings[0]["event"] == "device_not_found"
	assert missing_warnings[0]["request_id"] == "lab-trace-301"
	assert any(
		event.get("event") == "request_completed"
		and event.get("status_code") == 404
		and event.get("request_id") == "lab-trace-301"
		for event in events
	)
	assert "not-an-ip" not in output


def test_vite_origin_can_register_list_and_detect_duplicate_device(
	client: TestClient,
) -> None:
	origin = "http://localhost:5173"
	preflight = client.options(
		"/devices",
		headers={
			"Origin": origin,
			"Access-Control-Request-Method": "POST",
			"Access-Control-Request-Headers": "content-type,x-request-id",
		},
	)
	assert preflight.status_code == 200
	assert preflight.headers["Access-Control-Allow-Origin"] == origin
	assert re.fullmatch(r"[A-Za-z0-9_-]{1,64}", preflight.headers["X-Request-ID"])

	device = {
		"device_id": "RTR-CORS-401",
		"name": "CORS test router",
		"device_type": "router",
		"ip_address": "192.168.10.44",
	}
	registered = client.post("/devices", json=device, headers={"Origin": origin})
	assert registered.status_code == 201
	assert registered.headers["Access-Control-Allow-Origin"] == origin
	assert registered.json()["status"] == "online"

	listed = client.get(
		"/devices", params={"search": device["device_id"]}, headers={"Origin": origin}
	)
	assert listed.status_code == 200
	assert [entry["device_id"] for entry in listed.json()] == [device["device_id"]]

	duplicate = client.post("/devices", json=device, headers={"Origin": origin})
	assert duplicate.status_code == 409
	assert duplicate.json() == {"detail": "Device 'RTR-CORS-401' already exists"}


@pytest.mark.parametrize(
	"overrides",
	[
		{"name": ""},
		{"name": "   "},
		{"device_type": "firewall"},
	],
)
def test_device_registration_rejects_invalid_name_and_type(
	client: TestClient, overrides: dict[str, str]
) -> None:
	device = {
		"device_id": "RTR-INVALID-401",
		"name": "Valid test router",
		"device_type": "router",
		"ip_address": "192.168.10.45",
	}
	response = client.post("/devices", json={**device, **overrides})
	assert response.status_code == 422


def test_unexpected_error_is_logged_and_response_keeps_request_id(
	client: TestClient, json_log_stream: StringIO
) -> None:
	class FailingService:
		@staticmethod
		def get_device(device_id: str) -> None:
			raise RuntimeError("simulated failure")

	main_module.app.dependency_overrides[get_device_service] = FailingService
	try:
		response = client.get(
			"/devices/failing-device",
			headers={"X-Request-ID": "lab-trace-500"},
		)
	finally:
		main_module.app.dependency_overrides.pop(get_device_service, None)

	assert response.status_code == 500
	assert response.text == "Internal Server Error"
	assert response.headers["X-Request-ID"] == "lab-trace-500"
	events = json_events(json_log_stream.getvalue())
	assert any(
		event.get("event") == "request_failed"
		and event.get("level") == "error"
		and event.get("error_type") == "RuntimeError"
		and event.get("request_id") == "lab-trace-500"
		for event in events
	)
	assert any(
		event.get("event") == "request_completed"
		and event.get("status_code") == 500
		and event.get("request_id") == "lab-trace-500"
		for event in events
	)


def test_sensitive_fields_are_redacted_in_json_logs(
	json_log_stream: StringIO,
) -> None:
	logger = structlog.get_logger("app.redaction_test")
	logger.info(
		"redaction_probe",
		token="DEMO-DO-NOT-USE",
		device_id="RTR-TEST",
		API_KEY="DEMO-API-KEY",
		Authorization="DEMO-AUTHORIZATION",
		password="DEMO-PASSWORD",
		secret="DEMO-SECRET",
	)

	output = json_log_stream.getvalue()
	for fake_secret in (
		"DEMO-DO-NOT-USE",
		"DEMO-API-KEY",
		"DEMO-AUTHORIZATION",
		"DEMO-PASSWORD",
		"DEMO-SECRET",
	):
		assert fake_secret not in output
	event = next(
		entry for entry in json_events(output) if entry.get("event") == "redaction_probe"
	)
	assert event["token"] == "***"
	assert event["device_id"] == "RTR-TEST"
	assert event["API_KEY"] == "***"
	assert event["Authorization"] == "***"
	assert event["password"] == "***"
	assert event["secret"] == "***"


def test_device_list_filters_sorts_and_paginates_with_request_id(
	client: TestClient,
) -> None:
	devices = [
		{
			"device_id": "RTR-03",
			"name": "East Office Router",
			"device_type": "router",
			"ip_address": "192.168.10.53",
			"status": "online",
		},
		{
			"device_id": "SRV-02",
			"name": "Search Node",
			"device_type": "server",
			"ip_address": "192.168.10.52",
			"status": "offline",
		},
		{
			"device_id": "SWT-01",
			"name": "Core Switch",
			"device_type": "switch",
			"ip_address": "192.168.10.51",
			"status": "online",
		},
		{
			"device_id": "RTR-01",
			"name": "West Office Router",
			"device_type": "router",
			"ip_address": "192.168.10.50",
			"status": "offline",
		},
	]
	for device in devices:
		assert client.post("/devices", json=device).status_code == 201

	all_devices = client.get(
		"/devices", headers={"X-Request-ID": "device-list-all"}
	)
	assert all_devices.status_code == 200
	assert all_devices.headers["X-Request-ID"] == "device-list-all"
	assert [device["device_id"] for device in all_devices.json()] == [
		"RTR-01",
		"RTR-03",
		"SRV-02",
		"SWT-01",
	]

	filtered = client.get(
		"/devices",
		params={"status": "offline", "device_type": "router", "search": "WEST"},
	)
	assert filtered.status_code == 200
	assert [device["device_id"] for device in filtered.json()] == ["RTR-01"]

	page = client.get("/devices", params={"limit": 2, "offset": 1})
	assert [device["device_id"] for device in page.json()] == ["RTR-03", "SRV-02"]


def test_device_list_offset_without_limit_uses_default_page_size(
	client: TestClient,
) -> None:
	for index in range(DEFAULT_PAGE_SIZE + 2):
		device = {
			"device_id": f"device-{index:03}",
			"name": f"Device {index:03}",
			"device_type": "server",
			"ip_address": f"10.0.0.{index + 1}",
			"status": "online",
		}
		assert client.post("/devices", json=device).status_code == 201

	response = client.get("/devices", params={"offset": 2})
	assert response.status_code == 200
	assert len(response.json()) == DEFAULT_PAGE_SIZE
	assert response.json()[0]["device_id"] == "device-002"


@pytest.mark.parametrize(
	"params",
	[
		{"limit": 0},
		{"limit": 101},
		{"offset": -1},
	],
)
def test_device_list_rejects_invalid_pagination(
	client: TestClient, params: dict[str, int]
) -> None:
	response = client.get("/devices", params=params)
	assert response.status_code == 422
	assert "X-Request-ID" in response.headers