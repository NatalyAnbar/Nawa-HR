import pytest
from django.urls import reverse
from rest_framework.test import APIClient
from rest_framework import status
from django.utils import timezone

from accounts.models import User
from employees.models import Employee, RoleAssignment
from organization.models import Department, Role
from leaves.models import LeaveType, LeaveRequest, LeaveBalance, RoleLeaveAllowance


@pytest.fixture
def setup_data():
    # 1. Departments
    hr_dept = Department.objects.create(name="HR")
    it_dept = Department.objects.create(name="IT")

    # 2. Roles
    hr_role = Role.objects.create(name="HR Manager", department=hr_dept, access=Role.Access.HR)
    manager_role = Role.objects.create(name="Manager", department=it_dept)
    employee_role = Role.objects.create(name="Employee", department=it_dept)

    # 3. Users & Employees
    hr_user = User.objects.create_user(email="hr@test.com", password="password123")
    hr_emp = Employee.objects.create(user=hr_user, hire_date="2023-01-01")
    RoleAssignment.objects.create(employee=hr_emp, role=hr_role, started_at="2023-01-01")

    manager_user = User.objects.create_user(email="manager@test.com", password="password123")
    manager_emp = Employee.objects.create(user=manager_user, hire_date="2023-01-01")
    RoleAssignment.objects.create(employee=manager_emp, role=manager_role, started_at="2023-01-01")

    employee_user = User.objects.create_user(email="employee@test.com", password="password123")
    employee_emp = Employee.objects.create(user=employee_user, hire_date="2023-01-01", manager=manager_emp)
    RoleAssignment.objects.create(employee=employee_emp, role=employee_role, started_at="2023-01-01")

    # 4. Leave Types & Balances
    annual_leave = LeaveType.objects.create(name="Annual", max_days_per_year=21, is_paid=True)
    sick_leave = LeaveType.objects.create(name="Sick", max_days_per_year=14, is_paid=True)

    LeaveBalance.objects.create(employee=employee_emp, leave_type=annual_leave, year=2026, days=21)
    LeaveBalance.objects.create(employee=employee_emp, leave_type=sick_leave, year=2026, days=14)

    # 5. RoleLeaveAllowance
    RoleLeaveAllowance.objects.create(role=employee_role, leave_type=annual_leave, days=21)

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
            "leave_type": leave_type_public_id,
            "started_at": started_at,
            "ended_at": ended_at,
            "reason": reason,
        }
    return _generate


@pytest.mark.django_db
class TestLeaveType:
    def test_hr_can_create_leave_type(self, hr_client):
        url = reverse('leavetype-list')
        payload = {"name": "Unpaid", "max_days_per_year": 30, "is_paid": False}
        response = hr_client.post(url, payload, format='json')
        assert response.status_code == status.HTTP_201_CREATED

    def test_employee_cannot_create_leave_type(self, employee_client):
        url = reverse('leavetype-list')
        payload = {"name": "Unpaid", "max_days_per_year": 30, "is_paid": False}
        response = employee_client.post(url, payload, format='json')
        assert response.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
class TestRoleLeaveAllowance:
    def test_hr_can_create_allowance(self, hr_client, setup_data):
        url = reverse('roleleaveallowance-list')
        payload = {
            "role": str(setup_data["employee_emp"].assignments.first().role.public_id),
            "leave_type": str(setup_data["sick_leave"].public_id),
            "days": 14,
        }
        response = hr_client.post(url, payload, format='json')
        assert response.status_code == status.HTTP_201_CREATED

    def test_duplicate_allowance_is_rejected(self, hr_client, setup_data):
        url = reverse('roleleaveallowance-list')
        payload = {
            "role": str(setup_data["employee_emp"].assignments.first().role.public_id),
            "leave_type": str(setup_data["annual_leave"].public_id),
            "days": 21,
        }
        response = hr_client.post(url, payload, format='json')
        assert response.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
class TestLeaveRequestCreation:
    def test_employee_can_create_leave_request(self, employee_client, setup_data, leave_request_payload):
        url = reverse('leaverequest-list')
        payload = leave_request_payload(
            leave_type_public_id=str(setup_data["annual_leave"].public_id),
            started_at="2026-12-20",
            ended_at="2026-12-22",
        )
        response = employee_client.post(url, payload, format='json')
        assert response.status_code == status.HTTP_201_CREATED

    def test_overlapping_leave_request_is_rejected(self, employee_client, setup_data, leave_request_payload):
        # Create an initial pending request
        url = reverse('leaverequest-list')
        payload1 = leave_request_payload(
            leave_type_public_id=str(setup_data["annual_leave"].public_id),
            started_at="2026-12-20",
            ended_at="2026-12-22",
        )
        employee_client.post(url, payload1, format='json')

        # Try to create an overlapping request
        payload2 = leave_request_payload(
            leave_type_public_id=str(setup_data["annual_leave"].public_id),
            started_at="2026-12-21",
            ended_at="2026-12-23",
        )
        response = employee_client.post(url, payload2, format='json')
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_insufficient_balance_is_rejected(self, employee_client, setup_data, leave_request_payload):
        url = reverse('leaverequest-list')
        payload = leave_request_payload(
            leave_type_public_id=str(setup_data["annual_leave"].public_id),
            started_at="2026-12-20",
            ended_at="2027-01-30",  # more than 21 days
        )
        response = employee_client.post(url, payload, format='json')
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_start_date_after_end_date_is_rejected(self, employee_client, setup_data, leave_request_payload):
        url = reverse('leaverequest-list')
        payload = leave_request_payload(
            leave_type_public_id=str(setup_data["annual_leave"].public_id),
            started_at="2026-12-25",
            ended_at="2026-12-20",
        )
        response = employee_client.post(url, payload, format='json')
        assert response.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
class TestLeaveRequestVisibility:
    def test_employee_sees_only_own_requests(self, employee_client, setup_data):
        url = reverse('leaverequest-list')
        response = employee_client.get(url)
        assert response.status_code == status.HTTP_200_OK
        assert len(response.data) == 0  

    def test_manager_sees_only_team_requests(self, manager_client, setup_data):
        url = reverse('leaverequest-list')
        response = manager_client.get(url)
        assert response.status_code == status.HTTP_200_OK

    def test_hr_sees_all_requests(self, hr_client, setup_data):
        url = reverse('leaverequest-list')
        response = hr_client.get(url)
        assert response.status_code == status.HTTP_200_OK


@pytest.mark.django_db
class TestLeaveRequestApproval:
    def test_manager_can_approve_request(self, manager_client, setup_data, employee_client, leave_request_payload):
        # Employee creates a request
        url = reverse('leaverequest-list')
        payload = leave_request_payload(
            leave_type_public_id=str(setup_data["annual_leave"].public_id),
            started_at="2026-12-20",
            ended_at="2026-12-22",
        )
        resp = employee_client.post(url, payload, format='json')
        req_id = resp.data['id']

        # Manager approves
        approve_url = reverse('leaverequest-approve', kwargs={'public_id': req_id})
        response = manager_client.post(approve_url)

        print(response.data)
        assert response.status_code == status.HTTP_200_OK
        # Check balance decreased
        bal = LeaveBalance.objects.get(employee=setup_data["employee_emp"], leave_type=setup_data["annual_leave"])
        assert bal.days == 21 - 3  # 20,21,22 => 3 days

    # def test_manager_can_reject_request(self, manager_client, setup_data, employee_client, leave_request_payload):
    #     url = reverse('leaverequest-list')
    #     payload = leave_request_payload(
    #         leave_type_public_id=str(setup_data["annual_leave"].public_id),
    #         started_at="2026-12-20",
    #         ended_at="2026-12-22",
    #     )
    #     resp = employee_client.post(url, payload, format='json')
    #     req_id = resp.data['id']

    #     reject_url = reverse('leaverequest-reject', kwargs={'public_id': req_id})
    #     response = manager_client.post(reject_url)
    #     assert response.status_code == status.HTTP_200_OK
    #     bal = LeaveBalance.objects.get(employee=setup_data["employee_emp"], leave_type=setup_data["annual_leave"])
    #     assert bal.days == 21  # unchanged

    def test_non_manager_cannot_approve(self, employee_client, setup_data, leave_request_payload):
        # Employee creates request
        url = reverse('leaverequest-list')
        payload = leave_request_payload(
            leave_type_public_id=str(setup_data["annual_leave"].public_id),
            started_at="2026-12-20",
            ended_at="2026-12-22",
        )
        resp = employee_client.post(url, payload, format='json')
        req_id = resp.data['id']

        # Another employee tries to approve (self)
        approve_url = reverse('leaverequest-approve', kwargs={'public_id': req_id})
        response = employee_client.post(approve_url)
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_non_manager_cannot_reject(self, employee_client, setup_data, leave_request_payload):
        url = reverse('leaverequest-list')
        payload = leave_request_payload(
            leave_type_public_id=str(setup_data["annual_leave"].public_id),
            started_at="2026-12-20",
            ended_at="2026-12-22",
        )
        resp = employee_client.post(url, payload, format='json')
        req_id = resp.data['id']

        reject_url = reverse('leaverequest-reject', kwargs={'public_id': req_id})
        response = employee_client.post(reject_url)
        assert response.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
class TestLeaveBalanceVisibility:
    def test_hr_sees_all_balances(self, hr_client, setup_data):
        url = reverse('leavebalance-list')
        response = hr_client.get(url)
        assert response.status_code == status.HTTP_200_OK

    def test_employee_sees_only_own_balance(self, employee_client, setup_data):
        url = reverse('leavebalance-list')
        response = employee_client.get(url)
        assert response.status_code == status.HTTP_200_OK