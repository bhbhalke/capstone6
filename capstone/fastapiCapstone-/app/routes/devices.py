from fastapi import APIRouter, Depends, Query, status
import structlog

from app.dependencies import get_device_service
from app.models import (
	DeviceCreate,
	DeviceResponse,
	DeviceStatus,
	DeviceSummary,
	DeviceType,
	StatusUpdate,
)
from app.services.device_service import DeviceService
from app.services.probe import simulate_device_probe


router = APIRouter(prefix="/devices", tags=["devices"])
logger = structlog.get_logger(__name__)
DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 100


@router.post(
	"",
	response_model=DeviceResponse,
	status_code=status.HTTP_201_CREATED,
	responses={409: {"description": "A device with this ID already exists"}},
)
def register_device(
	device: DeviceCreate,
	service: DeviceService = Depends(get_device_service),
) -> DeviceResponse:
	logger.info("device_registration_requested", device_id=device.device_id)
	return service.register(device)


@router.get("", response_model=list[DeviceResponse])
def list_devices(
	status_filter: DeviceStatus | None = Query(default=None, alias="status"),
	device_type: DeviceType | None = None,
	search: str | None = None,
	limit: int | None = Query(default=None, ge=1, le=MAX_PAGE_SIZE),
	offset: int | None = Query(default=None, ge=0),
	service: DeviceService = Depends(get_device_service),
) -> list[DeviceResponse]:
	devices = service.list()
	if status_filter is not None:
		devices = [device for device in devices if device.status == status_filter]
	if device_type is not None:
		devices = [device for device in devices if device.device_type == device_type]
	if search is not None:
		search_term = search.casefold()
		devices = [
			device
			for device in devices
			if any(
				search_term in value.casefold()
				for value in (
					device.device_id,
					device.name,
					device.device_type,
					str(device.ip_address),
					device.status,
				)
			)
		]

	devices.sort(key=lambda device: device.device_id)
	if limit is None and offset is None:
		return devices

	start = offset or 0
	page_size = limit if limit is not None else DEFAULT_PAGE_SIZE
	return devices[start : start + page_size]


@router.get("/summary", response_model=DeviceSummary)
def get_device_summary(
	service: DeviceService = Depends(get_device_service),
) -> DeviceSummary:
	return service.get_device_summary()


@router.get(
	"/{device_id}",
	response_model=DeviceResponse,
	responses={404: {"description": "Device not found"}},
)
def get_device(
	device_id: str,
	service: DeviceService = Depends(get_device_service),
) -> DeviceResponse:
	return service.get_device(device_id)


@router.get(
	"/{device_id}/probe",
	responses={404: {"description": "Device not found"}},
)
async def probe_device(
	device_id: str,
	service: DeviceService = Depends(get_device_service),
) -> dict[str, str | bool]:
	service.get_device(device_id)
	return await simulate_device_probe(device_id)


@router.patch(
	"/{device_id}/status",
	response_model=DeviceResponse,
	responses={404: {"description": "Device not found"}},
)
def update_device_status(
	device_id: str,
	status_update: StatusUpdate,
	service: DeviceService = Depends(get_device_service),
) -> DeviceResponse:
	return service.update_status(device_id, status_update)
