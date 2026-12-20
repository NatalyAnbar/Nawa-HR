import pytest
from django.urls import reverse
from model_bakery import baker

from accounts.models import User
from employees.models import Employee, RoleAssignment
from organization.models import Department, Role


def invite_data(role, email="test@nawa.com", **extra_fields):
    """Build a valid payload for inviting a user."""
    return {
        "user": {
            "email": email,
            "first_name": "Nawa",
            "last_name": "HR",
        },
        "employment_type": "employee",
        "hire_date": "2026-11-01",
        "role": str(role.public_id),  
    } | extra_fields


@pytest.mark.django_db
class TestManagerAssignment:
    def test_create_employee_with_auto_manager(self, admin_client):
        """Test that an employee gets the department manager automatically."""
        manager_user = User.objects.create_user(
            email="ahmad@gmail.com", first_name="Ahmad", last_name="Essa"
        )
        employee_user = User.objects.create_user(
            email="samer@gmail.com", first_name="Samer", last_name="Haddad"
        )
        manager_employee = baker.make(Employee, user=manager_user)
        employee = baker.make(Employee, user=employee_user, manager=manager_employee)
        department = baker.make(Department, name="IT")
        role = baker.make(Role, access=Role.Access.ADMIN, department=department)
        baker.make(RoleAssignment, employee=employee, role=role)

        url = reverse("admin-employee-list")
        response = admin_client.post(
            url, invite_data(role, email="new.hire@nawa.com"), format="json"
        )

        assert response.status_code == 201, response.data
        new_employee = Employee.objects.get(user__email="new.hire@nawa.com")
        assert new_employee.manager == manager_employee

    def test_create_employee_with_custom_manager(self, admin_client):
        """Test that a manually provided manager overrides the auto-assignment."""
        url = reverse("admin-employee-list")

        role = baker.make(Role, access=Role.Access.ADMIN)

        manager_user = User.objects.create_user(
            email="ahmad@gmail.com", first_name="Ahmad", last_name="Essa"
        )
        manager_employee = baker.make(Employee, user=manager_user)

        response = admin_client.post(
            url,
            invite_data(role, input_manager=str(manager_employee.public_id)),
            format="json",
        )

        assert response.status_code == 201, response.data
        new_employee = Employee.objects.get(user__email="test@nawa.com")
        assert new_employee.manager == manager_employee

    def test_prevent_employee_being_own_manager(self, admin_client):
        """Test that an employee cannot be assigned as their own manager on update."""
        emp_user = User.objects.create_user(
            email="self.manager@gmail.com", first_name="Self", last_name="Manager"
        )
        emp = baker.make(Employee, user=emp_user)

        url = reverse("admin-employee-detail", kwargs={"public_id": emp.public_id})
        response = admin_client.patch(
            url, {"input_manager": str(emp.public_id)}, format="json"
        )

        assert response.status_code == 400, response.data

    def test_create_employee_with_no_manager_in_dept(self, admin_client):
        """Test that if no manager exists in the department, manager is set to None."""
        url = reverse("admin-employee-list")

        role = baker.make(Role, access=Role.Access.ADMIN)

        response = admin_client.post(
            url, invite_data(role, email="test@nawa.com"), format="json"
        )

        assert response.status_code == 201, response.data
        new_employee = Employee.objects.get(user__email="test@nawa.com")
        assert new_employee.manager is None