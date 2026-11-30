# NetPulse Device API

A small FastAPI modular monolith with in-memory device storage. No database is required.

Install dependencies with `pip install -r requirements.txt`, then start the API from this directory:

```bash
python -m uvicorn app.main:app --reload
```

Interactive API documentation is available at `/docs`.

Uvicorn is the ASGI server; FastAPI is the ASGI application. ASGI supports async endpoints such as the simulated probe. The probe currently performs a synchronous SQLAlchemy lookup before awaiting its simulation, a small-lab trade-off; production code should use a synchronous `def` route for synchronous database work or explicitly offload it from the event loop. Older WSGI interfaces are synchronous and do not provide ASGI's async request handling.

Device and alert records are stored in the local `netpulse.db` SQLite file and persist across application restarts. The database file is ignored by Git.