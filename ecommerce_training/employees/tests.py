from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from .models import Employee


class EmployeeSummaryTests(TestCase):
	def test_summary_includes_all_employees(self):
		Employee.objects.create(
			name="Alice", email="alice@example.com", department="Sales",
			salary=Decimal("1250.50"),
		)
		Employee.objects.create(
			name="Bob", email="bob@example.com", department="Support",
			salary=Decimal("750.25"), is_active=False,
		)

		response = self.client.get(reverse("employee-summary"))

		self.assertEqual(response.status_code, 200)
		self.assertEqual(response.json(), {
			"total_employees": 2,
			"total_salary": "2000.75",
		})

	def test_summary_with_no_employees(self):
		response = self.client.get(reverse("employee-summary"))

		self.assertEqual(response.status_code, 200)
		self.assertEqual(response.json(), {
			"total_employees": 0,
			"total_salary": "0.00",
		})

	def test_summary_rejects_post(self):
		response = self.client.post(reverse("employee-summary"))

		self.assertEqual(response.status_code, 405)
