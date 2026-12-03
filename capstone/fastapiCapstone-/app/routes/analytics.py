from fastapi import APIRouter, Depends

from app.dependencies import get_device_repository
from app.models import DeviceAnalyticsResponse
from app.repositories.contracts import DeviceRepository


router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/devices", response_model=DeviceAnalyticsResponse)
def get_device_analytics(
	repository: DeviceRepository = Depends(get_device_repository),
) -> DeviceAnalyticsResponse:
	return repository.get_device_analytics()