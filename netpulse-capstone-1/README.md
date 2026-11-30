# NetPulse Device API

A small FastAPI modular monolith with in-memory device storage. No database is required.

Install dependencies with `pip install -r requirements.txt`, then start the API from this directory:

```bash
uvicorn app.main:app --reload
```

Interactive API documentation is available at `/docs`.

Device and alert data are stored in memory only. They remain available while the application process is running and reset when it restarts.