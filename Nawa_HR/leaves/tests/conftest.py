import pytest
from rest_framework.test import APIClient

from accounts.models import User
from employees.models import Employee, RoleAssignment
from organization.models import Department, Role
from leaves.models import LeaveType, LeaveBalance, RoleLeaveAllowance


@pytest.fixture
def setup_data():
    # 1. Departments
    hr_dept = Department.objects.create(name="HR")
    it_dept = Department.objects.create(name="IT")

    # 2. Roles
    hr_role = Role.objects.create(
        name="HR Manager", department=hr_dept, access=Role.Access.HR
    )
    manager_role = Role.objects.create(name="Manager", department=it_dept)
    employee_role = Role.objects.create(name="Employee", department=it_dept)

    # 3. Users & Employees
    hr_user = User.objects.create_user(email="hr@test.com", password="password123")
    hr_emp = Employee.objects.create(user=hr_user, hire_date="2023-01-01")
    RoleAssignment.objects.create(
        employee=hr_emp, role=hr_role, started_at="2023-01-01"
    )

    manager_user = User.objects.create_user(
        email="manager@test.com", password="password123"
    )
    manager_emp = Employee.objects.create(user=manager_user, hire_date="2023-01-01")
    RoleAssignment.objects.create(
        employee=manager_emp, role=manager_role, started_at="2023-01-01"
    )

    employee_user = User.objects.create_user(
        email="employee@test.com", password="password123"
    )
    employee_emp = Employee.objects.create(
        user=employee_user, hire_date="2023-01-01", manager=manager_emp
    )
    RoleAssignment.objects.create(
        employee=employee_emp, role=employee_role, started_at="2023-01-01"
    )

    # 4. Leave Types & Balances
    annual_leave = LeaveType.objects.create(name="Annual", is_paid=True)
    sick_leave = LeaveType.objects.create(name="Sick", is_paid=True)

    LeaveBalance.objects.create(
        employee=employee_emp, leave_type=annual_leave, year=2026, days=21
    )
    LeaveBalance.objects.create(
        employee=employee_emp, leave_type=sick_leave, year=2026, days=14
    )

    # 5. RoleLeaveAllowance
    RoleLeaveAllowance.objects.create(
        role=employee_role, leave_type=annual_leave, days=21
    )

    return {
        "hr_user": hr_user,
        "manager_user": manager_user,
        "employee_user": employee_user,
        "employee_emp": employee_emp,
        "manager_emp": manager_emp,
        "annual_leave": annual_leave,
        "sick_leave": sick_leave,
    }


@pytest.fixture
def hr_client(setup_data):
    client = APIClient()
    client.force_authenticate(user=setup_data["hr_user"])
    return client


@pytest.fixture
def manager_client(setup_data):
    client = APIClient()
    client.force_authenticate(user=setup_data["manager_user"])
    return client


@pytest.fixture
def employee_client(setup_data):
    client = APIClient()
    client.force_authenticate(user=setup_data["employee_user"])
    return client


@pytest.fixture
def leave_request_payload():
    def _generate(leave_type_public_id, started_at, ended_at, reason="Vacation"):
        return {
            "in_leave_type": leave_type_public_id,
            "started_at": started_at,
            "ended_at": ended_at,
            "reason": reason,
        }

    return _generate
