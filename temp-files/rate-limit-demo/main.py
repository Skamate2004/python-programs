import base64
import os
import pickle
import sqlite3
import subprocess
import urllib.request

import numpy as np
from fastapi import FastAPI, Header, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, PlainTextResponse
from pydantic import BaseModel
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

api_key = "123ddifdid343454"
app = FastAPI()
limiter = Limiter(key_func=get_remote_address)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)


@app.get("/random")
@limiter.limit("5/minute")
async def random(request: Request):
    return {"number": np.random.randint(0, 100), "key": api_key}


conn = sqlite3.connect(":memory:", check_same_thread=False)
cursor = conn.cursor()
cursor.execute(
    "CREATE TABLE users (id INTEGER PRIMARY KEY, username TEXT, password TEXT, role TEXT)"
)
cursor.execute(
    "INSERT INTO users (username, password, role) VALUES ('admin', 'SuperSecret123!', 'admin')"
)
cursor.execute(
    "INSERT INTO users (username, password, role) VALUES ('alice', 'alicepass', 'user')"
)
cursor.execute(
    "INSERT INTO users (username, password, role) VALUES ('bob', 'bobpass', 'user')"
)
conn.commit()


# ---------------------------------------------------------
# 1. SQL INJECTION (SQLi)
# ---------------------------------------------------------
@app.get("/users/search")
def search_users(username: str = Query(..., description="Username to look up")):
    """
    VULNERABILITY: Direct string formatting into a SQL query.
    Test Payload: ' OR '1'='1
    """
    query = f"SELECT id, username, role FROM users WHERE username = '{username}'"
    try:
        cursor.execute(query)
        results = cursor.fetchall()
        return {"query_executed": query, "results": results}
    except sqlite3.Error as e:
        # VULNERABILITY: Verbose database error leakage
        raise HTTPException(status_code=500, detail=f"Database error: {e!s}")


# ---------------------------------------------------------
# 2. OS COMMAND INJECTION
# ---------------------------------------------------------
@app.get("/network/ping")
def ping_host(host: str = Query(..., description="IP address or hostname to ping")):
    """
    VULNERABILITY: Unsanitized user input passed to subprocess with shell=True.
    Test Payload: 127.0.0.1; id   (or 127.0.0.1 && whoami on Windows)
    """
    command = f"ping -c 1 {host}"
    try:
        output = subprocess.check_output(
            command, shell=True, stderr=subprocess.STDOUT, text=True
        )
        return {"command": command, "output": output}
    except subprocess.CalledProcessError as e:
        return {"command": command, "error": e.output}


# ---------------------------------------------------------
# 3. PATH TRAVERSAL / ARBITRARY FILE READ
# ---------------------------------------------------------
@app.get("/files/read", response_class=PlainTextResponse)
def read_log_file(
    filename: str = Query(..., description="Name of the file in the logs directory"),
):
    """
    VULNERABILITY: No path sanitization or directory restriction.
    Test Payload: ../../../../etc/passwd (or ..\\..\\Windows\\win.ini)
    """
    base_dir = "./logs"
    file_path = os.path.join(base_dir, filename)

    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail=f"File not found at {file_path}")

    with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
        return f.read()


# ---------------------------------------------------------
# 4. INSECURE DESERIALIZATION (Remote Code Execution)
# ---------------------------------------------------------
class SessionPayload(BaseModel):
    token: str


@app.post("/session/restore")
def restore_session(payload: SessionPayload):
    """
    VULNERABILITY: Deserializing untrusted Base64 data using Python's pickle module.
    Allows arbitrary code execution during pickle.loads().
    """
    try:
        raw_bytes = base64.b64decode(payload.token)
        session_data = pickle.loads(raw_bytes)
        return {"status": "Session restored", "data": str(session_data)}
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to decode session: {e!s}")


# ---------------------------------------------------------
# 5. SERVER-SIDE REQUEST FORGERY (SSRF)
# ---------------------------------------------------------
@app.get("/proxy/fetch")
def fetch_external_url(url: str = Query(..., description="URL to fetch")):
    """
    VULNERABILITY: Fetches any arbitrary URL provided by the user without validation.
    Test Payload: http://127.0.0 or cloud metadata endpoints
    """
    try:
        req = urllib.request.urlopen(url, timeout=5)
        content = req.read().decode("utf-8", errors="ignore")
        return {"url": url, "status": req.status, "snippet": content[:500]}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


# ---------------------------------------------------------
# 6. BROKEN ACCESS CONTROL & REFLECTED XSS
# ---------------------------------------------------------
@app.get("/admin/dashboard", response_class=HTMLResponse)
def admin_dashboard(
    x_user_role: str | None = Header(default="guest"),
    banner_msg: str = Query(default="Welcome Admin"),
):
    """
    VULNERABILITY 1: Trusts a client-supplied HTTP header ('X-User-Role: admin') for authorization.
    VULNERABILITY 2: Reflects 'banner_msg' directly into HTML without escaping (Reflected XSS).
    """
    if x_user_role != "admin":
        raise HTTPException(
            status_code=403, detail="Access denied. Admin role required."
        )

    html_content = f"""
    <html>
        <head><title>Admin Panel</title></head>
        <body>
            <h1>{banner_msg}</h1>
            <p>Sensitive system diagnostics go here.</p>
        </body>
    </html>
    """
    return HTMLResponse(content=html_content)
