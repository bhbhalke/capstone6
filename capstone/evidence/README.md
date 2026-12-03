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