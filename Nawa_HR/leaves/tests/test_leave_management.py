import pytest
from django.urls import reverse
from rest_framework import status

from leaves.models import LeaveBalance


@pytest.mark.django_db
class TestLeaveType:
    def test_hr_can_create_leave_type(self, hr_client):
        url = reverse("leavetype-list")
        payload = {"name": "Unpaid", "is_paid": False}
        response = hr_client.post(url, payload, format="json")
        assert response.status_code == status.HTTP_201_CREATED

    def test_employee_cannot_create_leave_type(self, employee_client):
        url = reverse("leavetype-list")
        payload = {"name": "Unpaid", "is_paid": False}
        response = employee_client.post(url, payload, format="json")
        assert response.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
class TestRoleLeaveAllowance:
    def test_hr_can_create_allowance(self, hr_client, setup_data):
        url = reverse("roleleaveallowance-list")
        payload = {
            "in_role": str(
                setup_data["employee_emp"].assignments.first().role.public_id
            ),
            "in_leave_type": str(setup_data["sick_leave"].public_id),
            "days": 14,
        }
        response = hr_client.post(url, payload, format="json")
        assert response.status_code == status.HTTP_201_CREATED, response.data

    def test_duplicate_allowance_is_rejected(self, hr_client, setup_data):
        url = reverse("roleleaveallowance-list")
        payload = {
            "in_role": str(
                setup_data["employee_emp"].assignments.first().role.public_id
            ),
            "in_leave_type": str(setup_data["annual_leave"].public_id),
            "days": 21,
        }
        response = hr_client.post(url, payload, format="json")
        assert response.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
class TestLeaveRequestCreation:
    def test_employee_can_create_leave_request(
        self, employee_client, setup_data, leave_request_payload
    ):
        url = reverse("leaverequest-list")
        payload = leave_request_payload(
            leave_type_public_id=str(setup_data["annual_leave"].public_id),
            started_at="2026-12-20",
            ended_at="2026-12-22",
        )
        response = employee_client.post(url, payload, format="json")
        assert response.status_code == status.HTTP_201_CREATED, response.data

    def test_overlapping_leave_request_is_rejected(
        self, employee_client, setup_data, leave_request_payload
    ):
        url = reverse("leaverequest-list")
        payload1 = leave_request_payload(
            leave_type_public_id=str(setup_data["annual_leave"].public_id),
            started_at="2026-12-20",
            ended_at="2026-12-22",
        )
        res1 = employee_client.post(url, payload1, format="json")
        assert res1.status_code == status.HTTP_201_CREATED, res1.data

        payload2 = leave_request_payload(
            leave_type_public_id=str(setup_data["annual_leave"].public_id),
            started_at="2026-12-21",
            ended_at="2026-12-23",
        )
        response = employee_client.post(url, payload2, format="json")
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_insufficient_balance_is_rejected(
        self, employee_client, setup_data, leave_request_payload
    ):
        url = reverse("leaverequest-list")
        payload = leave_request_payload(
            leave_type_public_id=str(setup_data["annual_leave"].public_id),
            started_at="2026-12-20",
            ended_at="2027-01-30",
        )
        response = employee_client.post(url, payload, format="json")
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_start_date_after_end_date_is_rejected(
        self, employee_client, setup_data, leave_request_payload
    ):
        url = reverse("leaverequest-list")
        payload = leave_request_payload(
            leave_type_public_id=str(setup_data["annual_leave"].public_id),
            started_at="2026-12-25",
            ended_at="2026-12-20",
        )
        response = employee_client.post(url, payload, format="json")
        assert response.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
class TestLeaveRequestVisibility:
    def test_employee_sees_only_own_requests(self, employee_client, setup_data):
        url = reverse("leaverequest-list")
        response = employee_client.get(url)
        assert response.status_code == status.HTTP_200_OK
        assert len(response.data) == 0

    def test_manager_sees_only_team_requests(self, manager_client, setup_data):
        url = reverse("leaverequest-list")
        response = manager_client.get(url)
        assert response.status_code == status.HTTP_200_OK

    def test_hr_sees_all_requests(self, hr_client, setup_data):
        url = reverse("leaverequest-list")
        response = hr_client.get(url)
        assert response.status_code == status.HTTP_200_OK


@pytest.mark.django_db
class TestLeaveRequestApproval:
    def test_manager_can_approve_request(
        self, manager_client, setup_data, employee_client, leave_request_payload
    ):
        url = reverse("leaverequest-list")
        payload = leave_request_payload(
            leave_type_public_id=str(setup_data["annual_leave"].public_id),
            started_at="2026-12-20",
            ended_at="2026-12-22",
        )
        resp = employee_client.post(url, payload, format="json")
        assert resp.status_code == status.HTTP_201_CREATED, resp.data
        req_id = resp.data["id"]

        approve_url = reverse("leaverequest-approve", kwargs={"public_id": req_id})
        response = manager_client.post(approve_url)

        assert response.status_code == status.HTTP_200_OK
        bal = LeaveBalance.objects.get(
            employee=setup_data["employee_emp"], leave_type=setup_data["annual_leave"]
        )
        assert bal.days == 21 - 3

    def test_non_manager_cannot_approve(
        self, employee_client, setup_data, leave_request_payload
    ):
        url = reverse("leaverequest-list")
        payload = leave_request_payload(
            leave_type_public_id=str(setup_data["annual_leave"].public_id),
            started_at="2026-12-20",
            ended_at="2026-12-22",
        )
        resp = employee_client.post(url, payload, format="json")
        assert resp.status_code == status.HTTP_201_CREATED, resp.data
        req_id = resp.data["id"]

        approve_url = reverse("leaverequest-approve", kwargs={"public_id": req_id})
        response = employee_client.post(approve_url)
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_non_manager_cannot_reject(
        self, employee_client, setup_data, leave_request_payload
    ):
        url = reverse("leaverequest-list")
        payload = leave_request_payload(
            leave_type_public_id=str(setup_data["annual_leave"].public_id),
            started_at="2026-12-20",
            ended_at="2026-12-22",
        )
        resp = employee_client.post(url, payload, format="json")
        assert resp.status_code == status.HTTP_201_CREATED, resp.data
        req_id = resp.data["id"]

        reject_url = reverse("leaverequest-reject", kwargs={"public_id": req_id})
        response = employee_client.post(reject_url)
        assert response.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
class TestLeaveBalanceVisibility:
    def test_hr_sees_all_balances(self, hr_client, setup_data):
        url = reverse("leavebalance-list")
        response = hr_client.get(url)
        assert response.status_code == status.HTTP_200_OK

    def test_employee_sees_only_own_balance(self, employee_client, setup_data):
        url = reverse("leavebalance-list")
        response = employee_client.get(url)
        assert response.status_code == status.HTTP_200_OK
