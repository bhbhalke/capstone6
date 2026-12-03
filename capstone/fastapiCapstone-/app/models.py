from datetime import datetime
from ipaddress import IPv4Address
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


DeviceType = Literal["router", "switch", "server"]
DeviceStatus = Literal["online", "offline"]


class DeviceCreate(BaseModel):
	model_config = ConfigDict(
		json_schema_extra={
			"examples": [
				{
					"device_id": "router-01",
					"name": "Main router",
					"device_type": "router",
					"ip_address": "192.168.1.10",
					"status": "online",
				}
			]
		}
	)

	device_id: str
	name: str = Field(min_length=1)
	device_type: DeviceType
	ip_address: IPv4Address
	status: DeviceStatus = "online"

	@field_validator("name")
	@classmethod
	def name_must_not_be_blank(cls, value: str) -> str:
		if not value.strip():
			raise ValueError("Device name must not be blank")
		return value


class DeviceResponse(BaseModel):
	device_id: str
	name: str
	device_type: DeviceType
	ip_address: IPv4Address
	status: DeviceStatus


class DeviceSummary(BaseModel):
	total_devices: int
	online_count: int
	offline_count: int
	device_types: list[DeviceType]


class DeviceTypeAnalytics(BaseModel):
	device_type: DeviceType
	online_count: int
	offline_count: int
	total_count: int


class DeviceAlertAnalytics(BaseModel):
	device_id: str
	device_name: str
	alert_count: int


class LatestAlertAnalytics(BaseModel):
	id: int
	device_id: str
	device_name: str
	message: str
	timestamp: datetime


class DeviceAnalyticsResponse(BaseModel):
	total_devices: int
	online_count: int
	offline_count: int
	by_device_type: list[DeviceTypeAnalytics]
	total_alerts: int
	alerts_per_device: list[DeviceAlertAnalytics]
	repeated_alert_devices: list[DeviceAlertAnalytics]
	latest_alerts: list[LatestAlertAnalytics]


class StatusUpdate(BaseModel):
	model_config = ConfigDict(json_schema_extra={"examples": [{"status": "offline"}]})

	status: DeviceStatus


class AlertResponse(BaseModel):
	device_id: str
	message: str
	timestamp: datetime


class HealthResponse(BaseModel):
	status: Literal["ok"]
