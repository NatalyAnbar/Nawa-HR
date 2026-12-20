from datetime import datetime, time, timedelta
from unittest.mock import patch

import pytest
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.urls import reverse
from django.utils import timezone
from model_bakery import baker
from rest_framework import status
from rest_framework.test import APIClient

from attendance.models import Attendance
from employees.models import Employee

User = get_user_model()

pytestmark = pytest.mark.django_db


def make_employee_client(email, first_name="Test", last_name="User"):
    user = User.objects.create_user(
        email=email,
        password="Test-password-123",
        first_name=first_name,
        last_name=last_name,
    )
    employee = baker.make(Employee, user=user)
    client = APIClient()
    client.force_authenticate(user=user)
    return employee, client


@pytest.fixture
def emp_a():
    return make_employee_client("emp_a@nawa.com", "Ali", "Ahmad")


@pytest.fixture
def emp_b():
    return make_employee_client("emp_b@nawa.com", "Sara", "Hassan")


class TestAttendancePermissionsAndVisibility:
    def test_anonymous_user_cannot_access_attendance(self):
        url = reverse("attendance-list")
        response = APIClient().get(url)
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_employee_sees_only_own_attendance_records(self, emp_a, emp_b):
        employee_a, client_a = emp_a
        employee_b, _ = emp_b

        today = timezone.localdate()
        own_record = baker.make(
            Attendance,
            employee=employee_a,
            day=today,
            check_in=time(9, 0),
            check_out=time(17, 0),
        )
        baker.make(
            Attendance,
            employee=employee_b,
            day=today,
            check_in=time(9, 30),
            check_out=time(17, 30),
        )

        response = client_a.get(reverse("attendance-list"))
        assert response.status_code == status.HTTP_200_OK, response.data

        results = (
            response.data["results"]
            if isinstance(response.data, dict)
            else response.data
        )
        assert len(results) == 1
        assert results[0]["id"] == str(own_record.public_id)
        assert results[0]["out_employee"] == "Ali Ahmad"

    def test_employee_cannot_retrieve_another_employees_record(self, emp_a, emp_b):
        _, client_a = emp_a
        employee_b, _ = emp_b

        other_record = baker.make(
            Attendance,
            employee=employee_b,
            day=timezone.localdate(),
            check_in=time(9, 0),
            check_out=None,
        )

        url = reverse("attendance-detail", kwargs={"public_id": other_record.public_id})
        response = client_a.get(url)
        assert response.status_code == status.HTTP_404_NOT_FOUND


class TestCheckInAction:
    def test_check_in_creates_today_record_with_server_time(self, emp_a):
        employee, client = emp_a
        fake_now = timezone.make_aware(datetime(2026, 12, 20, 8, 45, 0))

        with patch("attendance.views.timezone.now", return_value=fake_now):
            response = client.post(reverse("attendance-check-in"), format="json")

        assert response.status_code == status.HTTP_201_CREATED, response.data
        assert response.data["day"] == "2026-12-20"
        assert response.data["check_out"] is None
        assert response.data["out_employee"] == "Ali Ahmad"

        record = Attendance.objects.get(employee=employee, day=fake_now.date())
        assert record.check_in == time(8, 45, 0)
        assert record.check_out is None

    def test_duplicate_check_in_same_day_is_rejected(self, emp_a):
        employee, client = emp_a
        today = timezone.localdate()
        baker.make(
            Attendance,
            employee=employee,
            day=today,
            check_in=time(9, 0),
            check_out=None,
        )

        response = client.post(reverse("attendance-check-in"), format="json")
        assert response.status_code == status.HTTP_400_BAD_REQUEST, response.data
        assert Attendance.objects.filter(employee=employee, day=today).count() == 1

    def test_check_in_allowed_on_different_day(self, emp_a):
        employee, client = emp_a
        yesterday = timezone.localdate() - timedelta(days=1)
        baker.make(
            Attendance,
            employee=employee,
            day=yesterday,
            check_in=time(9, 0),
            check_out=time(17, 0),
        )

        response = client.post(reverse("attendance-check-in"), format="json")
        assert response.status_code == status.HTTP_201_CREATED, response.data
        assert Attendance.objects.filter(employee=employee).count() == 2


class TestCheckOutAction:
    def test_check_out_sets_server_time(self, emp_a):
        employee, client = emp_a
        record = baker.make(
            Attendance,
            employee=employee,
            day=timezone.localdate(),
            check_in=time(9, 0),
            check_out=None,
        )
        fake_now = timezone.make_aware(datetime(2026, 12, 20, 17, 15, 0))

        url = reverse("attendance-check-out", kwargs={"public_id": record.public_id})
        with patch("attendance.views.timezone.now", return_value=fake_now):
            response = client.post(url, format="json")

        assert response.status_code == status.HTTP_200_OK, response.data
        record.refresh_from_db()
        assert record.check_out == time(17, 15, 0)

    def test_duplicate_check_out_is_rejected(self, emp_a):
        employee, client = emp_a
        record = baker.make(
            Attendance,
            employee=employee,
            day=timezone.localdate(),
            check_in=time(9, 0),
            check_out=time(17, 0),
        )

        url = reverse("attendance-check-out", kwargs={"public_id": record.public_id})
        response = client.post(url, format="json")
        assert response.status_code == status.HTTP_400_BAD_REQUEST, response.data

    def test_employee_cannot_check_out_another_employees_record(self, emp_a, emp_b):
        _, client_a = emp_a
        employee_b, _ = emp_b

        record = baker.make(
            Attendance,
            employee=employee_b,
            day=timezone.localdate(),
            check_in=time(9, 0),
            check_out=None,
        )

        url = reverse("attendance-check-out", kwargs={"public_id": record.public_id})
        response = client_a.post(url, format="json")
        assert response.status_code == status.HTTP_404_NOT_FOUND


class TestAttendanceDatabaseConstraints:
    def test_unique_attendance_per_employee_per_day(self, emp_a):
        employee, _ = emp_a
        today = timezone.localdate()
        baker.make(
            Attendance,
            employee=employee,
            day=today,
            check_in=time(9, 0),
            check_out=None,
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                Attendance.objects.create(
                    employee=employee,
                    day=today,
                    check_in=time(10, 0),
                    check_out=None,
                )

    def test_check_out_before_check_in_violates_constraint(self, emp_a):
        employee, _ = emp_a
        with pytest.raises(IntegrityError):
            with transaction.atomic():
                Attendance.objects.create(
                    employee=employee,
                    day=timezone.localdate(),
                    check_in=time(17, 0),
                    check_out=time(9, 0),
                )
