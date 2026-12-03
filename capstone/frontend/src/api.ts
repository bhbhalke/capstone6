export type DeviceType = 'router' | 'switch' | 'server'
export type DeviceStatus = 'online' | 'offline'

export interface Device {
  device_id: string
  name: string
  device_type: DeviceType
  ip_address: string
  status: DeviceStatus
}

export interface DeviceCreate {
  device_id: string
  name: string
  device_type: DeviceType
  ip_address: string
  status: DeviceStatus
}

export interface DeviceFilters {
  search?: string
  status?: DeviceStatus
  device_type?: DeviceType
}

export interface DeviceTypeAnalytics {
  device_type: DeviceType
  online_count: number
  offline_count: number
  total_count: number
}

export interface DeviceAlertAnalytics {
  device_id: string
  device_name: string
  alert_count: number
}

export interface LatestAlertAnalytics {
  id: number
  device_id: string
  device_name: string
  message: string
  timestamp: string
}

export interface DeviceAnalytics {
  total_devices: number
  online_count: number
  offline_count: number
  by_device_type: DeviceTypeAnalytics[]
  total_alerts: number
  alerts_per_device: DeviceAlertAnalytics[]
  repeated_alert_devices: DeviceAlertAnalytics[]
  latest_alerts: LatestAlertAnalytics[]
}

function isDevice(value: unknown): value is Device {
  if (typeof value !== 'object' || value === null) return false

  const device = value as Record<string, unknown>
  return (
    typeof device.device_id === 'string' &&
    typeof device.name === 'string' &&
    (device.device_type === 'router' || device.device_type === 'switch' || device.device_type === 'server') &&
    typeof device.ip_address === 'string' &&
    (device.status === 'online' || device.status === 'offline')
  )
}

function isDeviceAnalytics(value: unknown): value is DeviceAnalytics {
  if (typeof value !== 'object' || value === null) return false
  const analytics = value as Record<string, unknown>
  return (
    typeof analytics.total_devices === 'number' &&
    typeof analytics.online_count === 'number' &&
    typeof analytics.offline_count === 'number' &&
    typeof analytics.total_alerts === 'number' &&
    Array.isArray(analytics.by_device_type) &&
    Array.isArray(analytics.alerts_per_device) &&
    Array.isArray(analytics.repeated_alert_devices) &&
    Array.isArray(analytics.latest_alerts)
  )
}

async function readResponse(response: Response): Promise<unknown> {
  return response.json().catch(() => null)
}

function errorMessage(payload: unknown, status: number): string {
  if (typeof payload === 'object' && payload !== null && 'detail' in payload) {
    const detail = (payload as { detail: unknown }).detail
    if (typeof detail === 'string') return detail
    if (Array.isArray(detail)) {
      return detail
        .map((issue) => {
          if (typeof issue === 'object' && issue !== null && 'msg' in issue) {
            return String((issue as { msg: unknown }).msg)
          }
          return String(issue)
        })
        .join('; ')
    }
  }
  return `Request failed with status ${status}.`
}

export async function fetchDevices(
  filters: DeviceFilters = {},
  signal?: AbortSignal,
): Promise<Device[]> {
  const query = new URLSearchParams()
  if (filters.search?.trim()) query.set('search', filters.search.trim())
  if (filters.status) query.set('status', filters.status)
  if (filters.device_type) query.set('device_type', filters.device_type)
  const suffix = query.size > 0 ? `?${query.toString()}` : ''
  const response = await fetch(`/devices${suffix}`, { signal })
  if (!response.ok) {
    throw new Error(errorMessage(await readResponse(response), response.status))
  }

  const payload: unknown = await readResponse(response)
  if (!Array.isArray(payload) || !payload.every(isDevice)) {
    throw new Error('The device API returned an unexpected response.')
  }

  return payload
}

export async function createDevice(device: DeviceCreate): Promise<Device> {
  const response = await fetch('/devices', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(device),
  })
  const payload: unknown = await readResponse(response)
  if (!response.ok) {
    throw new Error(errorMessage(payload, response.status))
  }
  if (!isDevice(payload)) {
    throw new Error('The device API returned an unexpected response.')
  }
  return payload
}

export async function fetchDeviceAnalytics(signal?: AbortSignal): Promise<DeviceAnalytics> {
  const response = await fetch('/analytics/devices', { signal })
  const payload: unknown = await readResponse(response)
  if (!response.ok) {
    throw new Error(errorMessage(payload, response.status))
  }
  if (!isDeviceAnalytics(payload)) {
    throw new Error('The analytics API returned an unexpected response.')
  }
  return payload
}