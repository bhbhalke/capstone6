from datetime import timezone

from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.orm import Session

from app.db.models import AlertRow, DeviceRow
from app.models import (
	AlertResponse,
	DeviceAlertAnalytics,
	DeviceAnalyticsResponse,
	DeviceResponse,
	DeviceStatus,
	DeviceTypeAnalytics,
	LatestAlertAnalytics,
	StatusUpdate,
)


class SQLAlchemyDeviceRepository:
	def __init__(self, session: Session) -> None:
		self._session = session

	def add_device(self, device: DeviceResponse) -> DeviceResponse:
		row = DeviceRow(
			device_id=device.device_id,
			name=device.name,
			device_type=device.device_type,
			ip_address=str(device.ip_address),
			status=device.status,
		)
		self._session.add(row)
		return self._to_device_response(row)

	def list_devices(self) -> list[DeviceResponse]:
		rows = self._session.scalars(select(DeviceRow)).all()
		return [self._to_device_response(row) for row in rows]

	def get_device(self, device_id: str) -> DeviceResponse | None:
		row = self._session.scalar(
			select(DeviceRow).where(DeviceRow.device_id == device_id)
		)
		return self._to_device_response(row) if row is not None else None

	def update_status(
		self, device_id: str, status: DeviceStatus | StatusUpdate
	) -> DeviceResponse | None:
		row = self._session.scalar(
			select(DeviceRow).where(DeviceRow.device_id == device_id)
		)
		if row is None:
			return None

		row.status = status.status if isinstance(status, StatusUpdate) else status
		return self._to_device_response(row)

	def save_alert(self, alert: AlertResponse) -> AlertResponse:
		row = AlertRow(
			device_id=alert.device_id,
			message=alert.message,
			timestamp=alert.timestamp,
		)
		self._session.add(row)
		return self._to_alert_response(row)

	def list_alerts(self) -> list[AlertResponse]:
		rows = self._session.scalars(select(AlertRow).order_by(AlertRow.id)).all()
		return [self._to_alert_response(row) for row in rows]

	def get_device_analytics(self) -> DeviceAnalyticsResponse:
		device_totals = self._session.execute(
			select(
				func.count(DeviceRow.device_id),
				func.sum(case((DeviceRow.status == "online", 1), else_=0)),
				func.sum(case((DeviceRow.status == "offline", 1), else_=0)),
			)
		).one()
		total_devices = int(device_totals[0] or 0)
		online_count = int(device_totals[1] or 0)
		offline_count = int(device_totals[2] or 0)

		known_types = ("router", "switch", "server")
		valid_device_state = or_(
			and_(
				DeviceRow.status == "online",
				DeviceRow.device_type.in_(known_types),
			),
			and_(
				DeviceRow.status == "offline",
				DeviceRow.device_type.in_(known_types),
			),
		)
		type_rows = self._session.execute(
			select(
				DeviceRow.device_type,
				DeviceRow.status,
				func.count(DeviceRow.device_id),
			)
			.where(valid_device_state)
			.group_by(DeviceRow.device_type, DeviceRow.status)
			.order_by(DeviceRow.device_type, DeviceRow.status)
		).all()
		type_counts = {
			device_type: {"online": 0, "offline": 0} for device_type in known_types
		}
		for device_type, device_status, count in type_rows:
			type_counts[device_type][device_status] = int(count)
		by_device_type = [
			DeviceTypeAnalytics(
				device_type=device_type,
				online_count=counts["online"],
				offline_count=counts["offline"],
				total_count=counts["online"] + counts["offline"],
			)
			for device_type, counts in type_counts.items()
		]

		total_alerts = int(
			self._session.scalar(select(func.count(AlertRow.id))) or 0
		)
		alert_count = func.count(AlertRow.id)
		alerts_per_device_query = (
			select(
				DeviceRow.device_id,
				DeviceRow.name,
				alert_count.label("alert_count"),
			)
			.select_from(DeviceRow)
			.outerjoin(AlertRow, AlertRow.device_id == DeviceRow.device_id)
			.group_by(DeviceRow.device_id, DeviceRow.name)
			.order_by(alert_count.desc(), DeviceRow.device_id)
		)
		alert_rows = self._session.execute(alerts_per_device_query).all()
		alerts_per_device = [
			DeviceAlertAnalytics(
				device_id=device_id,
				device_name=device_name,
				alert_count=int(count),
			)
			for device_id, device_name, count in alert_rows
		]

		repeated_rows = self._session.execute(
			select(
				DeviceRow.device_id,
				DeviceRow.name,
				alert_count.label("alert_count"),
			)
			.select_from(DeviceRow)
			.join(AlertRow, AlertRow.device_id == DeviceRow.device_id)
			.group_by(DeviceRow.device_id, DeviceRow.name)
			.having(alert_count > 1)
			.order_by(alert_count.desc(), DeviceRow.device_id)
		).all()
		repeated_alert_devices = [
			DeviceAlertAnalytics(
				device_id=device_id,
				device_name=device_name,
				alert_count=int(count),
			)
			for device_id, device_name, count in repeated_rows
		]

		latest_ranked = (
			select(
				AlertRow.id.label("id"),
				AlertRow.device_id.label("device_id"),
				AlertRow.message.label("message"),
				AlertRow.timestamp.label("timestamp"),
				func.row_number()
				.over(
					partition_by=AlertRow.device_id,
					order_by=(AlertRow.timestamp.desc(), AlertRow.id.desc()),
				)
				.label("alert_rank"),
			)
			.subquery()
		)
		latest_rows = self._session.execute(
			select(
				latest_ranked.c.id,
				latest_ranked.c.device_id,
				DeviceRow.name,
				latest_ranked.c.message,
				latest_ranked.c.timestamp,
			)
			.select_from(latest_ranked)
			.join(DeviceRow, DeviceRow.device_id == latest_ranked.c.device_id)
			.where(latest_ranked.c.alert_rank == 1)
			.order_by(
				latest_ranked.c.timestamp.desc(),
				latest_ranked.c.id.desc(),
			)
		).all()
		latest_alerts = [
			LatestAlertAnalytics(
				id=alert_id,
				device_id=device_id,
				device_name=device_name,
				message=message,
				timestamp=(
					timestamp.replace(tzinfo=timezone.utc)
					if timestamp.tzinfo is None
					else timestamp
				),
			)
			for alert_id, device_id, device_name, message, timestamp in latest_rows
		]

		return DeviceAnalyticsResponse(
			total_devices=total_devices,
			online_count=online_count,
			offline_count=offline_count,
			by_device_type=by_device_type,
			total_alerts=total_alerts,
			alerts_per_device=alerts_per_device,
			repeated_alert_devices=repeated_alert_devices,
			latest_alerts=latest_alerts,
		)

	@staticmethod
	def _to_device_response(row: DeviceRow) -> DeviceResponse:
		return DeviceResponse(
			device_id=row.device_id,
			name=row.name,
			device_type=row.device_type,
			ip_address=row.ip_address,
			status=row.status,
		)

	@staticmethod
	def _to_alert_response(row: AlertRow) -> AlertResponse:
		timestamp = row.timestamp
		if timestamp.tzinfo is None:
			timestamp = timestamp.replace(tzinfo=timezone.utc)
		return AlertResponse(
			device_id=row.device_id,
			message=row.message,
			timestamp=timestamp,
		)