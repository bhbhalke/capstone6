import { useEffect, useState } from 'react'
import { fetchDevices, type Device } from './api'
import './App.css'

type LoadState = 'loading' | 'ready' | 'empty' | 'error'

function App() {
  const [devices, setDevices] = useState<Device[]>([])
  const [loadState, setLoadState] = useState<LoadState>('loading')
  const [errorMessage, setErrorMessage] = useState('')
  const [refreshKey, setRefreshKey] = useState(0)

  useEffect(() => {
    const controller = new AbortController()

    async function loadDevices() {
      setLoadState('loading')
      setErrorMessage('')

      try {
        const result = await fetchDevices(controller.signal)
        setDevices(result)
        setLoadState(result.length > 0 ? 'ready' : 'empty')
      } catch (error) {
        if (controller.signal.aborted) return
        setErrorMessage(
          error instanceof Error ? error.message : 'Unable to load devices.',
        )
        setLoadState('error')
      }
    }

    void loadDevices()
    return () => controller.abort()
  }, [refreshKey])

  const onlineCount = devices.filter((device) => device.status === 'online').length
  const offlineCount = devices.filter((device) => device.status === 'offline').length

  return (
    <div className="app-shell">
      <header className="topbar">
        <a className="brand" href="/" aria-label="NetPulse home">
          <span className="brand-mark" aria-hidden="true">
            <span />
            <span />
            <span />
          </span>
          <span className="brand-name">NetPulse</span>
        </a>
        <div className="topbar-meta">
          <span className="environment-dot" aria-hidden="true" />
          <span>NETWORK OPERATIONS</span>
        </div>
      </header>

      <main className="main-content">
        <section className="page-heading" aria-labelledby="page-title">
          <div>
            <p className="eyebrow">INVENTORY / DEVICES</p>
            <h1 id="page-title">Device inventory</h1>
            <p className="page-description">Network assets across your environment</p>
          </div>
          <button
            className="refresh-button"
            type="button"
            onClick={() => setRefreshKey((key) => key + 1)}
            disabled={loadState === 'loading'}
          >
            <span aria-hidden="true" className="refresh-icon">↻</span>
            Refresh
          </button>
        </section>

        <section className="summary-grid" aria-label="Device totals" aria-busy={loadState === 'loading'}>
          <article className="summary-card summary-total">
            <div className="summary-label"><span className="summary-marker" />Total devices</div>
            <div className="summary-value">{loadState === 'loading' || loadState === 'error' ? '--' : devices.length}</div>
            <div className="summary-foot">Registered in NetPulse</div>
          </article>
          <article className="summary-card summary-online">
            <div className="summary-label"><span className="summary-marker" />Online</div>
            <div className="summary-value">{loadState === 'loading' || loadState === 'error' ? '--' : onlineCount}</div>
            <div className="summary-foot">Reporting operational</div>
          </article>
          <article className="summary-card summary-offline">
            <div className="summary-label"><span className="summary-marker" />Offline</div>
            <div className="summary-value">{loadState === 'loading' || loadState === 'error' ? '--' : offlineCount}</div>
            <div className="summary-foot">Require attention</div>
          </article>
        </section>

        <section className="inventory-section" aria-labelledby="inventory-title" aria-busy={loadState === 'loading'}>
          <div className="section-heading">
            <div>
              <p className="eyebrow">ASSET REGISTER</p>
              <h2 id="inventory-title">All devices</h2>
            </div>
            {loadState !== 'loading' && loadState !== 'error' && (
              <span className="record-count">{devices.length} records</span>
            )}
          </div>

          {loadState === 'loading' && (
            <div className="table-state" role="status" aria-live="polite">
              <span className="loading-spinner" aria-hidden="true" />
              <span>Loading device inventory…</span>
            </div>
          )}

          {loadState === 'error' && (
            <div className="table-state state-error" role="alert">
              <div className="state-symbol" aria-hidden="true">!</div>
              <h3>Inventory unavailable</h3>
              <p>{errorMessage}</p>
              <button className="state-action" type="button" onClick={() => setRefreshKey((key) => key + 1)}>
                Try again
              </button>
            </div>
          )}

          {loadState === 'empty' && (
            <div className="table-state" role="status" aria-live="polite">
              <div className="empty-symbol" aria-hidden="true">0</div>
              <h3>No devices registered</h3>
              <p>Devices will appear here when they are registered.</p>
            </div>
          )}

          {(loadState === 'ready' || loadState === 'loading') && (
            <div className="table-scroll">
              <table className="device-table">
                <caption className="visually-hidden">NetPulse device inventory</caption>
                <thead>
                  <tr>
                    <th scope="col">Device ID</th>
                    <th scope="col">Name</th>
                    <th scope="col">Type</th>
                    <th scope="col">IP address</th>
                    <th scope="col">Status</th>
                  </tr>
                </thead>
                <tbody>
                  {loadState === 'loading'
                    ? Array.from({ length: 4 }, (_, index) => (
                        <tr className="skeleton-row" key={index} aria-hidden="true">
                          <td><span /></td><td><span /></td><td><span /></td><td><span /></td><td><span /></td>
                        </tr>
                      ))
                    : devices.map((device) => (
                        <tr key={device.device_id}>
                          <td className="device-id">{device.device_id}</td>
                          <td className="device-name">{device.name}</td>
                          <td><span className={`type-label type-${device.device_type}`}>{device.device_type}</span></td>
                          <td className="ip-address">{device.ip_address}</td>
                          <td>
                            <span className={`status-label status-${device.status}`}>
                              <span className="status-dot" aria-hidden="true" />
                              {device.status}
                            </span>
                          </td>
                        </tr>
                      ))}
                </tbody>
              </table>
            </div>
          )}
        </section>

        <footer className="page-footer">
          <span>NETPULSE / DEVICE MANAGEMENT</span>
          <span>LIVE INVENTORY</span>
        </footer>
      </main>
    </div>
  )
}

export default App