import httpx


def get_orders():
    try:
        response = httpx.get(
            "http://localhost:8001/orders",
            timeout=5.0
        )

        response.raise_for_status()
        return response.json()

    except httpx.HTTPError:
        return None