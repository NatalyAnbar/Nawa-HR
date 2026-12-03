"""
Shared test fixtures: logged-in clients for people with HR or admin roles.

Permissions follow a person's current role, so these fixtures create a
real employee with a role assignment, not a superuser.
"""

from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.utils import timezone
from rest_framework.test import APIClient

from employees.models import Employee, RoleAssignment
from organization.models import Department, Role

User = get_user_model()


def make_staff(email, access, role_name):
    """An employee whose current role gives the given access level."""
    department, _ = Department.objects.get_or_create(name="Management")
    role, _ = Role.objects.get_or_create(
        name=role_name, department=department, defaults={"access": access}
    )
    user = User.objects.create_user(email=email, password="Test-password-123")
    today = timezone.localdate()
    employee = Employee.objects.create(user=user, hire_date=today - timedelta(days=60))
    RoleAssignment.objects.create(
        employee=employee, role=role, started_at=today - timedelta(days=30)
    )
    return employee


@pytest.fixture
def hr_employee(db):
    return make_staff("hr.staff@nawa.com", Role.Access.HR, "HR Manager")


@pytest.fixture
def admin_employee(db):
    return make_staff("admin.staff@nawa.com", Role.Access.ADMIN, "Company Admin")


@pytest.fixture
def hr_client(hr_employee):
    """A client logged in as someone whose current role is HR."""
    client = APIClient()
    client.force_authenticate(user=hr_employee.user)
    return client


@pytest.fixture
def admin_client(admin_employee):
    """A client logged in as someone whose current role is admin."""
    client = APIClient()
    client.force_authenticate(user=admin_employee.user)
    return client


@pytest.fixture()
def api_client():
    return APIClient()


@pytest.fixture
def superuser():
    """Create and return a superuser account."""
    return User.objects.create_superuser(
        email="superuser@gmail.com",
        password="password-123",
    )


@pytest.fixture
def superuser_client(superuser):
    """Return an APIClient authenticated as a superuser."""
    client = APIClient()
    client.force_authenticate(user=superuser)
    return client


@pytest.fixture(autouse=True)
def clear_throttle_cache():
    """Rate limits count in the cache; reset them so each test starts fresh."""
    cache.clear()
