# NetPulse Device API

A small FastAPI modular monolith with SQLite device and alert storage.

From this directory, install dependencies with `pip install -r requirements.txt`, then start the API:

```bash
python -m uvicorn app.main:app --reload
```

Interactive API documentation is available at `/docs`.

Run the backend tests with `python -m pytest -q`. Seed the 15 demo devices with
`python scripts/seed_devices.py`; repeating the command skips existing demo rows.
The SQLite database remains at the workspace root in `netpulse.db`.

`GET /analytics/devices` returns device totals, type/status breakdowns, alert
counts per device, repeated-alert devices, and the five latest alerts. Before
seeding Hands-on 7 demo alerts, back up the workspace database as
`netpulse.db.pre-h7-20261203.bak`. Run `python scripts/seed_demo_alerts.py`
twice to verify idempotency; `python scripts/seed_demo_alerts.py --remove-demo`
removes only alerts marked with the `DEMO:H7:` prefix.

Uvicorn is the ASGI server; FastAPI is the ASGI application. ASGI supports async endpoints such as the simulated probe. The probe currently performs a synchronous SQLAlchemy lookup before awaiting its simulation, a small-lab trade-off; production code should use a synchronous `def` route for synchronous database work or explicitly offload it from the event loop. Older WSGI interfaces are synchronous and do not provide ASGI's async request handling.

Device and alert records are stored in the local `netpulse.db` SQLite file and persist across application restarts. The database file is ignored by Git.

Structured request logs include fields such as `event`, `level`, `timestamp`, `request_id`, `method`, `path`, `status_code`, and `duration_ms`. A `request_id` identifies one HTTP request; a `device_id` identifies a device across requests. Pass a safe `X-Request-ID` header to correlate `device_status_changed`, `offline_alert_created`, and `request_completed` events. Status and alert events are logged when changes are staged, before the request transaction commits.

INFO records routine actions and completed requests; WARNING records handled domain errors; ERROR records unexpected failures with tracebacks. Avoid logging request bodies, personal data, credentials, connection URLs, or nested sensitive structures. Structlog redaction is only a last-resort safety net for top-level sensitive fields; it does not inspect standard-library messages, nested values, or traceback content.