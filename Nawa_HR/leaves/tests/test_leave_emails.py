import pytest
from django.core import mail
from django.urls import reverse
from rest_framework import status


@pytest.mark.django_db
class TestLeaveEmails:
    def test_approval_email_is_sent(
        self,
        manager_client,
        employee_client,
        setup_data,
        django_capture_on_commit_callbacks,
    ):
        url = reverse("leaverequest-list")
        payload = {
            "in_leave_type": str(setup_data["annual_leave"].public_id),
            "started_at": "2026-12-20",
            "ended_at": "2026-12-22",
            "reason": "Vacation",
        }
        resp = employee_client.post(url, payload, format="json")
        req_id = resp.data["id"]

        mail.outbox = []

        # Capture the on_commit callback and execute it
        with django_capture_on_commit_callbacks(execute=True):
            approve_url = reverse("leaverequest-approve", kwargs={"public_id": req_id})
            response = manager_client.post(approve_url)

        assert response.status_code == status.HTTP_200_OK
        assert len(mail.outbox) == 1
        email = mail.outbox[0]
        assert email.subject == "Leave Request Approved"
        assert email.to == [setup_data["employee_user"].email]
        assert "approved" in email.body.lower()

    def test_rejection_email_is_sent(self, manager_client, employee_client, setup_data):
        url = reverse("leaverequest-list")
        payload = {
            "in_leave_type": str(setup_data["annual_leave"].public_id),
            "started_at": "2026-12-20",
            "ended_at": "2026-12-22",
            "reason": "Vacation",
        }
        resp = employee_client.post(url, payload, format="json")
        req_id = resp.data["id"]

        mail.outbox = []

        reject_url = reverse("leaverequest-reject", kwargs={"public_id": req_id})
        response = manager_client.post(reject_url)
        assert response.status_code == status.HTTP_200_OK

        assert len(mail.outbox) == 1
        email = mail.outbox[0]
        assert email.subject == "Leave Request Rejected"
        assert email.to == [setup_data["employee_user"].email]
        assert "rejected" in email.body.lower()

    def test_cancellation_email_is_sent(self, employee_client, setup_data):
        url = reverse("leaverequest-list")
        payload = {
            "in_leave_type": str(setup_data["annual_leave"].public_id),
            "started_at": "2026-12-20",
            "ended_at": "2026-12-22",
            "reason": "Vacation",
        }
        resp = employee_client.post(url, payload, format="json")
        req_id = resp.data["id"]

        mail.outbox = []

        cancel_url = reverse("leaverequest-cancel", kwargs={"public_id": req_id})
        response = employee_client.post(cancel_url)
        assert response.status_code == status.HTTP_200_OK

        assert len(mail.outbox) == 1
        email = mail.outbox[0]
        assert email.subject == "Leave Request Cancelled"
        assert email.to == [setup_data["employee_user"].email]
        assert "cancelled" in email.body.lower()
