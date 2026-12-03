# NetPulse

NetPulse is an incremental FastAPI, SQLite, and React dashboard project.

## Backend

Install the Python dependencies from the workspace root:

```bash
python -m pip install -r api/requirements.txt
```

Start the API from `api/`:

```bash
cd api
python -m uvicorn app.main:app --reload
```

The API docs are available at <http://127.0.0.1:8000/docs>. Run backend tests
from `api/` with `python -m pytest -q`. Seed the demo inventory twice safely
with `python scripts/seed_devices.py`; the SQLite file stays at the workspace
root as `netpulse.db`.

## Dashboard

In a second terminal:

```bash
cd client
npm install
npm run dev
```

Vite proxies API requests to the local FastAPI server at
<http://127.0.0.1:8000>.