from decimal import Decimal

from django.db.models import Count, Sum
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET
from .models import Employee
from .services import get_orders


@require_GET
def employee_summary(request):
    totals = Employee.objects.aggregate(
        total_employees=Count("id"),
        total_salary=Sum("salary"),
    )
    if totals["total_salary"] is None:
        totals["total_salary"] = Decimal("0.00")
    return JsonResponse(totals)


def employee_list(request):
    employees = Employee.objects.all()

    return render(
        request,
        "employees/employee_list.html",
        {"employees": employees}
    )


def order_list(request):
    orders = get_orders()

    return render(
        request,
        "employees/order_list.html",
        {"orders": orders,
        "service_unavailable": orders is None
        }
    )