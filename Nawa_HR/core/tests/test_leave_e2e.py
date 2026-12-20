"""
End-to-end tests for the leave request flow.

Employee submits -> Manager approves -> Balance deducted -> Email sent.
"""

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from model_bakery import baker
from rest_framework.test import APIClient

from leaves.models import LeaveType, LeaveBalance
from organization.models import Role, Department
from employees.models import Employee, RoleAssignment

User = get_user_model()

pytestmark = pytest.mark.django_db

PASSWORD = "Test-password-123"


@pytest.fixture
def leave_setup():
    """Create a department, roles, a manager, an employee, and leave balances."""
    dept = baker.make(Department, name="Engineering")
    manager_role = baker.make(Role, name="Manager", department=dept)
    employee_role = baker.make(Role, name="Employee", department=dept)

    manager_user = User.objects.create_user(email="manager@nawa.com", password=PASSWORD)
    manager_emp = Employee.objects.create(user=manager_user, hire_date="2023-01-01")
    RoleAssignment.objects.create(
        employee=manager_emp, role=manager_role, started_at="2023-01-01"
    )

    employee_user = User.objects.create_user(
        email="employee@nawa.com", password=PASSWORD
    )
    employee_emp = Employee.objects.create(
        user=employee_user, hire_date="2023-01-01", manager=manager_emp
    )
    RoleAssignment.objects.create(
        employee=employee_emp, role=employee_role, started_at="2023-01-01"
    )

    annual_leave = LeaveType.objects.create(name="Annual", is_paid=True)
    LeaveBalance.objects.create(
        employee=employee_emp, leave_type=annual_leave, year=2026, days=21
    )

    return {
        "manager_user": manager_user,
        "employee_user": employee_user,
        "employee_emp": employee_emp,
        "annual_leave": annual_leave,
    }


@pytest.fixture
def manager_client(leave_setup):
    client = APIClient()
    client.force_authenticate(user=leave_setup["manager_user"])
    return client


@pytest.fixture
def employee_client(leave_setup):
    client = APIClient()
    client.force_authenticate(user=leave_setup["employee_user"])
    return client


class TestLeaveRequestFlow:
    def test_full_leave_flow(
        self,
        leave_setup,
        employee_client,
        manager_client,
        mailoutbox,
        django_capture_on_commit_callbacks,
    ):
        """
        Full E2E flow:
        1. Employee submits a leave request.
        2. Manager approves it.
        3. Leave balance is deducted.
        4. Approval email is sent.
        """
        # 1. Employee submits a leave request
        response = employee_client.post(
            reverse("leaverequest-list"),
            {
                "in_leave_type": str(leave_setup["annual_leave"].public_id),
                "started_at": "2026-12-20",
                "ended_at": "2026-12-22",
                "reason": "Vacation",
            },
            format="json",
        )
        assert response.status_code == 201
        leave_request_id = response.data["id"]

        # 2. Manager approves the request (capture on_commit callback)
        with django_capture_on_commit_callbacks(execute=True):
            response = manager_client.post(
                reverse("leaverequest-approve", kwargs={"public_id": leave_request_id})
            )
        assert response.status_code == 200

        # 3. Leave balance is deducted (20, 21, 22 => 3 working days)
        balance = LeaveBalance.objects.get(
            employee=leave_setup["employee_emp"],
            leave_type=leave_setup["annual_leave"],
        )
        assert balance.days == 21 - 3

        # 4. Approval email is sent
        assert len(mailoutbox) == 1
        email = mailoutbox[0]
        assert email.subject == "Leave Request Approved"
        assert email.to == [leave_setup["employee_user"].email]
        assert "approved" in email.body.lower()
