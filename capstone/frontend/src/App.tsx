import { useEffect, useState, type FormEvent } from 'react'
import {
  createDevice,
  fetchDeviceAnalytics,
  fetchDevices,
  type Device,
  type DeviceAnalytics,
  type DeviceStatus,
  type DeviceType,
} from './api'
import './App.css'

type DataState = 'loading' | 'ready' | 'empty' | 'error'

interface DeviceForm {
  device_id: string
  name: string
  device_type: DeviceType
  ip_address: string
  status: DeviceStatus
}

const emptyForm: DeviceForm = {
  device_id: '',
  name: '',
  device_type: 'router',
  ip_address: '',
  status: 'online',
}

function App() {
  const [inventory, setInventory] = useState<Device[]>([])
  const [inventoryState, setInventoryState] = useState<DataState>('loading')
  const [errorMessage, setErrorMessage] = useState('')
  const [analytics, setAnalytics] = useState<DeviceAnalytics | null>(null)
  const [analyticsState, setAnalyticsState] = useState<DataState>('loading')
  const [analyticsError, setAnalyticsError] = useState('')
  const [filterResult, setFilterResult] = useState<{ key: string; devices: Device[] } | null>(null)
  const [filterError, setFilterError] = useState<{ key: string; message: string } | null>(null)
  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState<DeviceStatus | ''>('')
  const [typeFilter, setTypeFilter] = useState<DeviceType | ''>('')
  const [refreshKey, setRefreshKey] = useState(0)
  const [isFormOpen, setIsFormOpen] = useState(false)
  const [form, setForm] = useState<DeviceForm>(emptyForm)
  const [formError, setFormError] = useState('')
  const [successMessage, setSuccessMessage] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)

  useEffect(() => {
    const controller = new AbortController()

    async function loadInventory() {
      try {
        const devices = await fetchDevices({}, controller.signal)
        setInventory(devices)
        setInventoryState(devices.length > 0 ? 'ready' : 'empty')
      } catch {
        if (controller.signal.aborted) return
        setErrorMessage('The device service could not be reached. Check the API connection and try again.')
        setInventoryState('error')
      }
    }

    void loadInventory()
    return () => controller.abort()
  }, [refreshKey])

  useEffect(() => {
    const controller = new AbortController()

    async function loadAnalytics() {
      try {
        const result = await fetchDeviceAnalytics(controller.signal)
        setAnalytics(result)
        setAnalyticsError('')
        setAnalyticsState('ready')
      } catch (error) {
        if (controller.signal.aborted) return
        setAnalyticsError(error instanceof Error ? error.message : 'Unable to load device analytics.')
        setAnalyticsState('error')
      }
    }

    void loadAnalytics()
    return () => controller.abort()
  }, [refreshKey])

  useEffect(() => {
    const controller = new AbortController()
    const hasFilters = Boolean(search.trim() || statusFilter || typeFilter)
    if (!hasFilters) return () => controller.abort()

    const key = JSON.stringify([search.trim(), statusFilter, typeFilter])
    const timer = window.setTimeout(async () => {
      try {
        const devices = await fetchDevices(
          {
            search: search.trim() || undefined,
            status: statusFilter || undefined,
            device_type: typeFilter || undefined,
          },
          controller.signal,
        )
        setFilterResult({ key, devices })
        setFilterError(null)
      } catch (error) {
        if (controller.signal.aborted) return
        setFilterError({
          key,
          message: error instanceof Error ? error.message : 'Unable to load matching devices.',
        })
      }
    }, search.trim() ? 220 : 0)

    return () => {
      window.clearTimeout(timer)
      controller.abort()
    }
  }, [search, statusFilter, typeFilter])

  useEffect(() => {
    if (!isFormOpen) return
    function closeOnEscape(event: KeyboardEvent) {
      if (event.key === 'Escape' && !isSubmitting) setIsFormOpen(false)
    }
    window.addEventListener('keydown', closeOnEscape)
    return () => window.removeEventListener('keydown', closeOnEscape)
  }, [isFormOpen, isSubmitting])

  const onlineCount = inventory.filter((device) => device.status === 'online').length
  const offlineCount = inventory.filter((device) => device.status === 'offline').length
  const hasFilters = Boolean(search.trim() || statusFilter || typeFilter)
  const activeFilterKey = JSON.stringify([search.trim(), statusFilter, typeFilter])
  const activeFilterError = filterError?.key === activeFilterKey ? filterError.message : ''
  const activeFilterResult = filterResult?.key === activeFilterKey ? filterResult.devices : null
  const visibleDevices = hasFilters ? activeFilterResult ?? [] : inventory
  const tableState: DataState = inventoryState === 'error'
    ? 'error'
    : inventoryState === 'loading'
      ? 'loading'
      : hasFilters
        ? activeFilterError
          ? 'error'
          : activeFilterResult === null
            ? 'loading'
            : activeFilterResult.length > 0 ? 'ready' : 'empty'
        : inventory.length > 0 ? 'ready' : 'empty'
  const showTableLoading = tableState === 'loading'
  const showTableError = tableState === 'error'
  const showEmpty = tableState === 'empty'

  function clearFilters() {
    setSearch('')
    setStatusFilter('')
    setTypeFilter('')
  }

  function refreshInventory() {
    setErrorMessage('')
    setInventoryState('loading')
    setAnalyticsError('')
    setAnalyticsState('loading')
    setRefreshKey((key) => key + 1)
  }

  function openForm() {
    setForm(emptyForm)
    setFormError('')
    setSuccessMessage('')
    setIsFormOpen(true)
  }

  async function submitDevice(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setFormError('')
    setSuccessMessage('')

    const device = {
      ...form,
      device_id: form.device_id.trim(),
      name: form.name.trim(),
      ip_address: form.ip_address.trim(),
    }

    if (!device.device_id || !device.name || !device.ip_address) {
      setFormError('Complete all required fields before registering the device.')
      return
    }

    setIsSubmitting(true)
    try {
      const registered = await createDevice(device)
      setIsFormOpen(false)
      setForm(emptyForm)
      clearFilters()
      setSuccessMessage(`${registered.name} was registered successfully.`)
      refreshInventory()
    } catch (error) {
      setFormError(error instanceof Error ? error.message : 'Unable to register this device.')
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <div className="app-shell">
      <header className="topbar">
        <a className="brand" href="/" aria-label="NetPulse home">
          <span className="brand-mark" aria-hidden="true"><span /><span /><span /></span>
          <span className="brand-name">NetPulse</span>
        </a>
        <div className="topbar-meta"><span className="environment-dot" aria-hidden="true" /><span>NETWORK OPERATIONS</span></div>
      </header>

      <main className="main-content">
        <section className="page-heading" aria-labelledby="page-title">
          <div>
            <p className="eyebrow">INVENTORY / DEVICES</p>
            <h1 id="page-title">Device inventory</h1>
            <p className="page-description">Network assets across your environment</p>
          </div>
          <div className="heading-actions">
            <button
              className="refresh-button"
              type="button"
              onClick={refreshInventory}
              disabled={showTableLoading}
            >
              <span aria-hidden="true" className="refresh-icon">↻</span>Refresh
            </button>
            <button className="add-button" type="button" onClick={openForm}>
              <span aria-hidden="true">+</span>Add Device
            </button>
          </div>
        </section>

        {successMessage && <div className="success-banner" role="status" aria-live="polite">{successMessage}</div>}

        <section className="summary-grid" aria-label="Device totals" aria-busy={inventoryState === 'loading'}>
          <article className="summary-card summary-total">
            <div className="summary-label"><span className="summary-marker" />Total devices</div>
            <div className="summary-value">{inventoryState === 'loading' || inventoryState === 'error' ? '--' : inventory.length}</div>
            <div className="summary-foot">Registered in NetPulse</div>
          </article>
          <article className="summary-card summary-online">
            <div className="summary-label"><span className="summary-marker" />Online</div>
            <div className="summary-value">{inventoryState === 'loading' || inventoryState === 'error' ? '--' : onlineCount}</div>
            <div className="summary-foot">Reporting operational</div>
          </article>
          <article className="summary-card summary-offline">
            <div className="summary-label"><span className="summary-marker" />Offline</div>
            <div className="summary-value">{inventoryState === 'loading' || inventoryState === 'error' ? '--' : offlineCount}</div>
            <div className="summary-foot">Require attention</div>
          </article>
        </section>

        <section className="analytics-grid" aria-label="Device and alert analytics">
          <article className="analytics-panel" aria-labelledby="device-analytics-title" aria-busy={analyticsState === 'loading'}>
            <div className="section-heading analytics-heading">
              <div><p className="eyebrow">FLEET HEALTH</p><h2 id="device-analytics-title">Device analytics</h2></div>
              {analyticsState === 'ready' && analytics && <span className="record-count">{analytics.total_devices} devices</span>}
            </div>
            {analyticsState === 'loading' && <div className="analytics-state" role="status">Loading device analytics…</div>}
            {analyticsState === 'error' && <div className="analytics-state state-error" role="alert">{analyticsError}</div>}
            {analyticsState === 'ready' && analytics && (
              analytics.total_devices === 0 ? (
                <div className="analytics-state">No device data available yet.</div>
              ) : (
                <div className="type-analytics-list">
                  <div className="analytics-legend"><span><i className="legend-online" />Online</span><span><i className="legend-offline" />Offline</span></div>
                  {analytics.by_device_type.map((group) => {
                    const onlineShare = group.total_count > 0 ? (group.online_count / group.total_count) * 100 : 0
                    const offlineShare = group.total_count > 0 ? (group.offline_count / group.total_count) * 100 : 0
                    return (
                      <div className="type-analytics-row" key={group.device_type}>
                        <div className="type-analytics-heading"><span>{group.device_type}</span><span>{group.total_count} devices</span></div>
                        <div className="stacked-track" role="img" aria-label={`${group.device_type}: ${group.online_count} online, ${group.offline_count} offline`}>
                          <span className="stacked-online" style={{ width: `${onlineShare}%` }} />
                          <span className="stacked-offline" style={{ width: `${offlineShare}%` }} />
                        </div>
                        <div className="type-analytics-counts"><span>{group.online_count} online</span><span>{group.offline_count} offline</span></div>
                      </div>
                    )
                  })}
                </div>
              )
            )}
          </article>

          <article className="analytics-panel alert-analytics-panel" aria-labelledby="alert-analytics-title" aria-busy={analyticsState === 'loading'}>
            <div className="section-heading analytics-heading">
              <div><p className="eyebrow">SIGNAL / EVENTS</p><h2 id="alert-analytics-title">Alert analytics</h2></div>
              {analyticsState === 'ready' && analytics && <span className="record-count">{analytics.total_alerts} alerts</span>}
            </div>
            {analyticsState === 'loading' && <div className="analytics-state" role="status">Loading alert analytics…</div>}
            {analyticsState === 'error' && <div className="analytics-state state-error" role="alert">{analyticsError}</div>}
            {analyticsState === 'ready' && analytics && (
              <div className="alert-analytics-content">
                <div className="alert-metrics">
                  <div><span>Total alerts</span><strong>{analytics.total_alerts}</strong></div>
                  <div><span>Repeated-alert devices</span><strong>{analytics.repeated_alert_devices.length}</strong></div>
                </div>
                <div className="alert-detail-block">
                  <h3>Repeated-alert devices</h3>
                  {analytics.repeated_alert_devices.length === 0 ? (
                    <p className="analytics-empty">No devices have repeated alerts.</p>
                  ) : (
                    <div className="repeat-table-wrap">
                      <table className="repeat-table">
                        <caption className="visually-hidden">Devices with more than one alert</caption>
                        <thead><tr><th scope="col">Device</th><th scope="col">Alerts</th></tr></thead>
                        <tbody>{analytics.repeated_alert_devices.map((device) => (
                          <tr key={device.device_id}>
                            <td><span>{device.device_name}</span><small>{device.device_id}</small></td>
                            <td><strong>{device.alert_count}</strong></td>
                          </tr>
                        ))}</tbody>
                      </table>
                    </div>
                  )}
                </div>
                <div className="alert-detail-block latest-alert-block">
                  <h3>Latest alerts</h3>
                  {analytics.latest_alerts.length === 0 ? (
                    <p className="analytics-empty">No alerts recorded yet.</p>
                  ) : (
                    <ol className="latest-alert-list">
                      {analytics.latest_alerts.slice(0, 4).map((alert) => (
                        <li key={alert.id}>
                          <span className="latest-alert-mark" aria-hidden="true" />
                          <div><p>{alert.message}</p><small>{alert.device_name} · {alert.device_id}</small></div>
                          <time dateTime={alert.timestamp}>{new Date(alert.timestamp).toLocaleString()}</time>
                        </li>
                      ))}
                    </ol>
                  )}
                </div>
              </div>
            )}
          </article>
        </section>

        <section className="inventory-section" aria-labelledby="inventory-title" aria-busy={showTableLoading}>
          <div className="section-heading">
            <div>
              <p className="eyebrow">ASSET REGISTER</p>
              <h2 id="inventory-title">All devices</h2>
            </div>
            {!showTableLoading && !showTableError && <span className="record-count">{visibleDevices.length} records</span>}
          </div>

          <div className="filter-toolbar">
            <label className="search-control">
              <span className="search-icon" aria-hidden="true">⌕</span>
              <span className="visually-hidden">Search devices by name, ID, or IP address</span>
              <input
                type="search"
                value={search}
                onChange={(event) => setSearch(event.target.value)}
                placeholder="Search name, ID or IP"
              />
            </label>
            <label className="filter-control">
              <span>Status</span>
              <select value={statusFilter} onChange={(event) => setStatusFilter(event.target.value as DeviceStatus | '')}>
                <option value="">All statuses</option>
                <option value="online">Online</option>
                <option value="offline">Offline</option>
              </select>
            </label>
            <label className="filter-control">
              <span>Device type</span>
              <select value={typeFilter} onChange={(event) => setTypeFilter(event.target.value as DeviceType | '')}>
                <option value="">All types</option>
                <option value="router">Router</option>
                <option value="switch">Switch</option>
                <option value="server">Server</option>
              </select>
            </label>
            {hasFilters && <button className="clear-button" type="button" onClick={clearFilters}>Clear filters</button>}
          </div>

          {showTableLoading && (
            <div className="table-state" role="status" aria-live="polite"><span className="loading-spinner" aria-hidden="true" /><span>Loading device inventory…</span></div>
          )}

          {showTableError && (
            <div className="table-state state-error" role="alert">
              <div className="state-symbol" aria-hidden="true">!</div>
              <h3>Inventory unavailable</h3>
              <p>{activeFilterError || errorMessage || 'The device service could not be reached. Check the API connection and try again.'}</p>
              <button className="state-action" type="button" onClick={refreshInventory}>Try again</button>
            </div>
          )}

          {showEmpty && (
            <div className="table-state" role="status" aria-live="polite">
              <div className="empty-symbol" aria-hidden="true">0</div>
              <h3>{hasFilters ? 'No matching devices' : 'No devices registered'}</h3>
              <p>{hasFilters ? 'Try another search or clear the selected filters.' : 'Devices will appear here when they are registered.'}</p>
              {hasFilters && <button className="state-action" type="button" onClick={clearFilters}>Clear filters</button>}
            </div>
          )}

          {tableState === 'ready' && !showTableLoading && !showTableError && (
            <div className="table-scroll">
              <table className="device-table">
                <caption className="visually-hidden">NetPulse device inventory</caption>
                <thead><tr><th scope="col">Device ID</th><th scope="col">Name</th><th scope="col">Type</th><th scope="col">IP address</th><th scope="col">Status</th></tr></thead>
                <tbody>{visibleDevices.map((device) => (
                  <tr key={device.device_id}>
                    <td className="device-id">{device.device_id}</td>
                    <td className="device-name">{device.name}</td>
                    <td><span className={`type-label type-${device.device_type}`}>{device.device_type}</span></td>
                    <td className="ip-address">{device.ip_address}</td>
                    <td><span className={`status-label status-${device.status}`}><span className="status-dot" aria-hidden="true" />{device.status}</span></td>
                  </tr>
                ))}</tbody>
              </table>
            </div>
          )}
        </section>

        <footer className="page-footer"><span>NETPULSE / DEVICE MANAGEMENT</span><span>LIVE INVENTORY</span></footer>
      </main>

      {isFormOpen && (
        <div className="modal-backdrop" onMouseDown={(event) => { if (event.target === event.currentTarget && !isSubmitting) setIsFormOpen(false) }}>
          <section className="device-modal" role="dialog" aria-modal="true" aria-labelledby="form-title" aria-describedby="form-description">
            <div className="modal-heading">
              <div><p className="eyebrow">DEVICE REGISTER</p><h2 id="form-title">Add device</h2><p id="form-description">Enter the network device details to register it.</p></div>
              <button className="modal-close" type="button" aria-label="Close add device form" disabled={isSubmitting} onClick={() => setIsFormOpen(false)}>×</button>
            </div>
            <form className="device-form" onSubmit={submitDevice}>
              <label>Device ID<input autoFocus required value={form.device_id} onChange={(event) => setForm({ ...form, device_id: event.target.value })} placeholder="e.g. RTR-106" /></label>
              <label>Device name<input required value={form.name} onChange={(event) => setForm({ ...form, name: event.target.value })} placeholder="e.g. Chennai-Edge-Router" /></label>
              <label>Device type<select value={form.device_type} onChange={(event) => setForm({ ...form, device_type: event.target.value as DeviceType })}><option value="router">Router</option><option value="switch">Switch</option><option value="server">Server</option></select></label>
              <label>IP address<input required inputMode="decimal" pattern="(?:[0-9]{1,3}\.){3}[0-9]{1,3}" value={form.ip_address} onChange={(event) => setForm({ ...form, ip_address: event.target.value })} placeholder="192.168.80.10" /></label>
              <label>Status<select value={form.status} onChange={(event) => setForm({ ...form, status: event.target.value as DeviceStatus })}><option value="online">Online</option><option value="offline">Offline</option></select></label>
              {formError && <div className="form-error" role="alert">{formError}</div>}
              <div className="form-actions">
                <button className="refresh-button" type="button" disabled={isSubmitting} onClick={() => setIsFormOpen(false)}>Cancel</button>
                <button className="add-button" type="submit" disabled={isSubmitting}>{isSubmitting ? <><span className="button-spinner" aria-hidden="true" />Registering…</> : 'Register device'}</button>
              </div>
            </form>
          </section>
        </div>
      )}
    </div>
  )
}

export default App