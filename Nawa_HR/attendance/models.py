from django.db import models
from core.models import PublicIdModel
from employees.models import Employee


class Attendance(PublicIdModel):
    """
    Represents a daily attendance record for an employee.
    One record per employee per day, with check-in and check-out times.
    """
    employee = models.ForeignKey(
        Employee,
        on_delete=models.CASCADE,
        related_name='attendance',
    )
    day = models.DateField(
        help_text="The date of the attendance record."
    )
    check_in = models.TimeField(
        help_text="The time the employee checked in."
    )
    check_out = models.TimeField(
        blank=True,
        null=True,
        help_text="The time the employee checked out (nullable until they leave)."
    )

    class Meta:
        constraints = [
            # Ensure only one attendance record per employee per day
            models.UniqueConstraint(
                fields=['employee', 'day'],
                name='unique_attendance_per_employee_per_day'
            ),
            # Ensure check-out time is after check-in time (when provided)
            models.CheckConstraint(
                condition=models.Q(check_in__lt=models.F('check_out')),
                name='attendance_check_out_after_check_in'
            )
        ]

    def __str__(self):
        return f"{self.employee} - {self.day}"