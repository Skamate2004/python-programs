import unittest
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

from fastapi_order_service.main import DJANGO_BASE_URL, app


class EmployeeEndpointTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    @patch("fastapi_order_service.main.httpx.get")
    def test_employee_endpoints_forward_django_totals(self, get):
        get.return_value.json.return_value = {
            "total_employees": 2,
            "total_salary": "2000.75",
        }

        for path, expected in (
            ("/employees/summary", {"total_employees": 2, "total_salary": "2000.75"}),
            ("/employees/total", {"total_employees": 2}),
            ("/employees/total-salary", {"total_salary": "2000.75"}),
        ):
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json(), expected)

        self.assertEqual(get.call_count, 3)
        get.assert_called_with(f"{DJANGO_BASE_URL}/employees/summary/", timeout=5.0)

    @patch("fastapi_order_service.main.httpx.get")
    def test_django_unavailable_returns_bad_gateway(self, get):
        get.side_effect = httpx.ConnectError("Connection refused")

        response = self.client.get("/employees/summary")

        self.assertEqual(response.status_code, 502)
        self.assertEqual(response.json(), {"detail": "Django employee service unavailable"})

    @patch("fastapi_order_service.main.httpx.get")
    def test_django_error_response_returns_bad_gateway(self, get):
        get.return_value.raise_for_status.side_effect = httpx.HTTPStatusError(
            "Server error", request=httpx.Request("GET", DJANGO_BASE_URL),
            response=httpx.Response(500),
        )

        response = self.client.get("/employees/total")

        self.assertEqual(response.status_code, 502)

    @patch("fastapi_order_service.main.httpx.get")
    def test_invalid_django_json_returns_bad_gateway(self, get):
        get.return_value.json.side_effect = ValueError("Invalid JSON")

        response = self.client.get("/employees/total-salary")

        self.assertEqual(response.status_code, 502)