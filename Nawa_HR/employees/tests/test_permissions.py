"""
Who can do what: HR manages employees and regular roles, the admin
manages the company structure and decides who is HR.
"""

from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone
from model_bakery import baker
from rest_framework.test import APIClient

from employees.models import Employee, RoleAssignment
from organization.models import Role

User = get_user_model()

pytestmark = pytest.mark.django_db


def today():
    return timezone.localdate()


# --- Building people ---


def make_employee(email):
    """An employee hired 60 days ago, with no role yet."""
    user = User.objects.create_user(email=email, password="Test-password-123")
    return Employee.objects.create(user=user, hire_date=today() - timedelta(days=60))


def give_role(employee, role, started_at=None):
    """Open a current assignment for the employee in the given role."""
    return RoleAssignment.objects.create(
        employee=employee,
        role=role,
        started_at=started_at or today() - timedelta(days=30),
    )


def client_for(employee):
    client = APIClient()
    client.force_authenticate(user=employee.user)
    return client


# --- Fixtures ---


@pytest.fixture
def hr_role():
    return baker.make(Role, name="HR Manager", access=Role.Access.HR)


@pytest.fixture
def admin_role():
    return baker.make(Role, name="Company Admin", access=Role.Access.ADMIN)


@pytest.fixture
def developer_role():
    return baker.make(Role, name="Backend Developer", access=Role.Access.EMPLOYEE)


@pytest.fixture
def hr(hr_role):
    employee = make_employee("hr@nawa.com")
    give_role(employee, hr_role)
    return employee


@pytest.fixture
def admin(admin_role):
    employee = make_employee("admin@nawa.com")
    give_role(employee, admin_role)
    return employee


@pytest.fixture
def developer(developer_role):
    employee = make_employee("dev@nawa.com")
    give_role(employee, developer_role)
    return employee


@pytest.fixture
def newcomer():
    """An employee with no role yet, waiting to be assigned one."""
    return make_employee("new@nawa.com")


def assignment_data(employee, role, started_at=None):
    return {
        "in_employee": str(employee.public_id),
        "role": str(role.public_id),
        "started_at": (started_at or today()).isoformat(),
    }


# --- IsHR: employees ---


class TestHRPermission:
    def test_hr_can_list_employees(self, hr):
        response = client_for(hr).get(reverse("employee-list"))

        assert response.status_code == 200

    def test_regular_employee_cannot_list_employees(self, developer):
        response = client_for(developer).get(reverse("employee-list"))

        assert response.status_code == 403

    def test_admin_is_not_hr(self, admin):
        response = client_for(admin).get(reverse("employee-list"))

        assert response.status_code == 403

    def test_anonymous_user_must_log_in(self):
        response = APIClient().get(reverse("employee-list"))

        assert response.status_code == 401

    def test_former_hr_loses_access(self, hr, developer_role):
        # Moved out of HR: the HR assignment ends, a regular one starts
        current = hr.assignments.get(ended_at__isnull=True)
        current.ended_at = today()
        current.save(update_fields=["ended_at"])
        give_role(hr, developer_role, started_at=today())

        response = client_for(hr).get(reverse("employee-list"))

        assert response.status_code == 403


# --- IsAdmin: company structure ---


class TestAdminPermission:
    def test_admin_can_create_department(self, admin):
        response = client_for(admin).post(
            reverse("department-list"), {"name": "Finance"}, format="json"
        )

        assert response.status_code == 201

    def test_hr_cannot_create_department(self, hr):
        response = client_for(hr).post(
            reverse("department-list"), {"name": "Finance"}, format="json"
        )

        assert response.status_code == 403

    def test_regular_employee_cannot_create_department(self, developer):
        response = client_for(developer).post(
            reverse("department-list"), {"name": "Finance"}, format="json"
        )

        assert response.status_code == 403


# --- Role assignments by HR: regular roles only ---


class TestHRAssignments:
    def test_hr_assigns_regular_role(self, hr, newcomer, developer_role):
        response = client_for(hr).post(
            reverse("assignment-list"),
            assignment_data(newcomer, developer_role),
            format="json",
        )

        assert response.status_code == 201
        assert newcomer.assignments.get(ended_at__isnull=True).role == developer_role

    def test_hr_cannot_assign_hr_role(self, hr, newcomer, hr_role):
        response = client_for(hr).post(
            reverse("assignment-list"),
            assignment_data(newcomer, hr_role),
            format="json",
        )

        assert response.status_code == 400
        assert "role" in response.data
        assert not newcomer.assignments.exists()

    def test_hr_cannot_assign_admin_role(self, hr, newcomer, admin_role):
        response = client_for(hr).post(
            reverse("assignment-list"),
            assignment_data(newcomer, admin_role),
            format="json",
        )

        assert response.status_code == 400
        assert "role" in response.data

    def test_hr_cannot_change_own_role(self, hr, developer_role):
        response = client_for(hr).post(
            reverse("assignment-list"),
            assignment_data(hr, developer_role),
            format="json",
        )

        assert response.status_code == 400
        assert "employee" in response.data

    def test_regular_employee_cannot_assign_roles(
        self, developer, newcomer, developer_role
    ):
        response = client_for(developer).post(
            reverse("assignment-list"),
            assignment_data(newcomer, developer_role),
            format="json",
        )

        assert response.status_code == 403

    def test_new_role_cannot_start_while_current_one_is_open(
        self, hr, developer, developer_role
    ):
        response = client_for(hr).post(
            reverse("assignment-list"),
            assignment_data(developer, developer_role),
            format="json",
        )

        assert response.status_code == 400

    def test_new_role_can_start_after_current_one_ended(
        self, hr, developer, developer_role
    ):
        current = developer.assignments.get(ended_at__isnull=True)
        current.ended_at = today()
        current.save(update_fields=["ended_at"])

        response = client_for(hr).post(
            reverse("assignment-list"),
            assignment_data(developer, developer_role),
            format="json",
        )

        assert response.status_code == 201

    def test_assignments_cannot_be_deleted(self, hr, developer):
        assignment = developer.assignments.get()

        response = client_for(hr).delete(
            reverse("assignment-detail", kwargs={"public_id": assignment.public_id})
        )

        assert response.status_code == 405


# --- Role assignments by the admin: HR and admin roles only ---


class TestAdminAssignments:
    def test_admin_assigns_hr_role(self, admin, newcomer, hr_role):
        response = client_for(admin).post(
            reverse("admin-assignment-list"),
            assignment_data(newcomer, hr_role),
            format="json",
        )

        assert response.status_code == 201

    def test_new_hr_can_then_manage_employees(self, admin, newcomer, hr_role):
        client_for(admin).post(
            reverse("admin-assignment-list"),
            assignment_data(newcomer, hr_role),
            format="json",
        )

        response = client_for(newcomer).get(reverse("employee-list"))

        assert response.status_code == 200

    def test_admin_cannot_assign_regular_role(self, admin, newcomer, developer_role):
        response = client_for(admin).post(
            reverse("admin-assignment-list"),
            assignment_data(newcomer, developer_role),
            format="json",
        )

        assert response.status_code == 400
        assert "role" in response.data

    def test_admin_cannot_change_own_role(self, admin, hr_role):
        response = client_for(admin).post(
            reverse("admin-assignment-list"),
            assignment_data(admin, hr_role),
            format="json",
        )

        assert response.status_code == 400
        assert "employee" in response.data

    def test_hr_cannot_use_admin_endpoint(self, hr, newcomer, hr_role):
        response = client_for(hr).post(
            reverse("admin-assignment-list"),
            assignment_data(newcomer, hr_role),
            format="json",
        )

        assert response.status_code == 403
