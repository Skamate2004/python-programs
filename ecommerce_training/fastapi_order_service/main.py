import os

import httpx
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

app = FastAPI(title="Customer Order Service")
DJANGO_BASE_URL = os.environ.get("DJANGO_BASE_URL", "http://localhost:8000").rstrip("/")


class Order(BaseModel):
    id: int
    customer: str
    total: float
    status: str


orders = [
    Order(
        id=101,
        customer="Rahul",
        total=2500,
        status="PLACED"
    ),
    Order(
        id=102,
        customer="Priya",
        total=4500,
        status="SHIPPED"
    )
]


def get_employee_summary():
    try:
        response = httpx.get(f"{DJANGO_BASE_URL}/employees/summary/", timeout=5.0)
        response.raise_for_status()
        return response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise HTTPException(status_code=502, detail="Django employee service unavailable") from exc


@app.get("/employees/summary")
def employee_summary():
    return get_employee_summary()


@app.get("/employees/total")
def total_employees():
    return {"total_employees": get_employee_summary()["total_employees"]}


@app.get("/employees/total-salary")
def total_salary():
    return {"total_salary": get_employee_summary()["total_salary"]}


@app.get("/orders")
def get_orders():
    return orders


@app.get("/orders/{order_id}")
def get_order(order_id: int):
    for order in orders:
        if order.id == order_id:
            return order

    raise HTTPException(
        status_code=404,
        detail="Order not found"
    )


@app.post("/orders")
def create_order(order: Order):
    orders.append(order)
    return order