export type DeviceType = 'router' | 'switch' | 'server'
export type DeviceStatus = 'online' | 'offline'

export interface Device {
  device_id: string
  name: string
  device_type: DeviceType
  ip_address: string
  status: DeviceStatus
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

export async function fetchDevices(signal?: AbortSignal): Promise<Device[]> {
  const response = await fetch('/devices', { signal })
  if (!response.ok) {
    throw new Error(`Request failed with status ${response.status}.`)
  }

  const payload: unknown = await response.json()
  if (!Array.isArray(payload) || !payload.every(isDevice)) {
    throw new Error('The device API returned an unexpected response.')
  }

  return payload
}