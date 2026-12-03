# NetPulse Capstone 6 Evidence

## Verification

- Backend: `python -m pytest -q` completed with **31 passed** and one existing Starlette/httpx deprecation warning.
- Frontend: `npm run lint` passed; `npm run build` passed with TypeScript and Vite production output.
- Live API: `GET /devices` returned HTTP 200 and a JSON list. The Vite proxy also returned HTTP 200 for `/devices`.

## Registration

Swagger `POST /devices` returned **201 Created** for:

```json
{
  "device_id": "RTR-SWAGGER-106",
  "name": "Swagger-Evidence-Router",
  "device_type": "router",
  "ip_address": "192.168.80.11",
  "status": "online"
}
```

The React Add Device form registered `RTR-106` / `Chennai-Edge-Router` at `192.168.80.10`. The form closed, showed success feedback, and refreshed the inventory from SQLite. A duplicate `RTR-106` submission displayed the backend's 409 detail: `Device 'RTR-106' already exists`.

## Dashboard And Filters

The final live inventory contains 17 devices: **13 online and 4 offline**. The summary remains based on the full inventory while the table is filtered.

- Search `Chennai`: 1 matching device.
- Status `Offline`: 4 devices.
- Device type `Router`: 7 devices.
- Search `Chennai` + status `Online` + type `Router`: 1 device.
- Clear Filters: restored all 17 device rows.

## Screenshots

- `swagger-registration.png` - Swagger 201 response body and headers.
- `add-device-form.png` - Add Device form before submission.
- `react-registration-success.png` - successful registration and refreshed dashboard.
- `registration-duplicate-error.png` - duplicate device error shown in the form.
- `search-chennai.png` - text search result.
- `filter-status-offline.png` - offline-only results.
- `filter-type-router.png` - router-only results.
- `combined-filters.png` - combined search, status, and device-type result.
- `clear-filters-dashboard.png` - all inventory restored after clearing filters.
- `final-dashboard.png` - final dashboard with full inventory and summary counts.

## Hands-on 7 Analytics

### Schema And Queries

Analytics uses the existing SQLite tables without adding a device/alert relationship or changing API contracts:

- `devices`: `device_id`, `name`, `device_type`, `ip_address`, `status`.
- `alerts`: `id`, `device_id`, `message`, `timestamp`.
- The repository joins on `alerts.device_id = devices.device_id`. A left outer join retains devices with zero alerts; an inner join plus `HAVING COUNT(alerts.id) > 1` identifies repeated-alert devices. Type/status counts use `GROUP BY`; the latest-alert-per-device list uses `ROW_NUMBER()` partitioned by device ID and ordered by timestamp then alert ID descending.

`EXPLAIN QUERY PLAN` initially showed an automatic covering index for the left join and full alert scans for repeated/latest queries. Added `ix_alerts_device_id_timestamp_id` on `(device_id, timestamp DESC, id DESC)`. The verified plans then used this persistent covering index for left joins, repeated-alert joins, and latest-alert ordering. The type/status summary scans the 17-row device table and uses a temporary grouping B-tree.

### Live Analytics Result

`GET /analytics/devices` returned HTTP 200 with:

- 17 devices: 13 online, 4 offline.
- Router: 5 online, 2 offline; switch: 4 online, 1 offline; server: 4 online, 1 offline.
- 4 alerts total; 1 repeated-alert device: `RTR-106` (3 alerts).
- Latest alerts: alert IDs 4 (`RTR-SWAGGER-106`) and 3 (`RTR-106`).

The API response screenshot is `h7-analytics-api-response.png`; the dashboard screenshot is `h7-dashboard-analytics.png`.

### Demo Alerts And Backup

Before writing demo alerts, `netpulse.db` was backed up using SQLite's backup API to:

`/home/bhbhalke615/Desktop/netpulse-before-h7-demo-alerts-20261203.db`

The backup passed `PRAGMA integrity_check` and contained the original 17 devices and 0 alerts. The seed then inserted only four marked alerts:

- Alert ID 1, `RTR-106`, `[DEMO-HANDSON7:ALERT-01]`.
- Alert ID 2, `RTR-106`, `[DEMO-HANDSON7:ALERT-02]`.
- Alert ID 3, `RTR-106`, `[DEMO-HANDSON7:ALERT-03]`.
- Alert ID 4, `RTR-SWAGGER-106`, `[DEMO-HANDSON7:ALERT-04]`.

The first run inserted 4; the repeat run inserted 0 and skipped 4. Device rows were unchanged. Isolated tests verify `python scripts/seed_demo_alerts.py --cleanup` removes only alerts whose messages start with `[DEMO-HANDSON7:` and leaves unrelated alerts/devices intact. Run that command from `capstone/fastapiCapstone-` to reverse the demo rows.

### Validation And Browser Note

- Backend: **35 passed**, one pre-existing Starlette/httpx deprecation warning.
- Frontend: `npm run lint` passed and `npm run build` passed.
- `git diff --check` passed before the final evidence update; it is rerun for the checkpoint.
- The Swagger UI JavaScript CDN failed to load in the integrated browser, so the endpoint was verified directly and its raw JSON response was captured. `/docs` remains available for a browser with access to the Swagger CDN.

Screenshots: `h7-dashboard-analytics.png` and `h7-analytics-api-response.png`.