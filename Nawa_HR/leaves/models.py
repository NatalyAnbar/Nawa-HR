from django.db import models
from django.db.models import F
from leaves.utils import calculate_working_days
from core.models import PublicIdModel
from employees.models import Employee
from organization.models import Role


class LeaveType(PublicIdModel):
    """
    Represents a type of leave (Annual, Sick, Unpaid).
    """
    name = models.CharField(max_length=100)
    max_days_per_year = models.PositiveIntegerField(help_text="Maximum allowed days per year")
    is_paid = models.BooleanField(default=False)

    def __str__(self):
        return self.name


class LeaveRequest(PublicIdModel):
    """
    Represents an employee's request for leave.
    """
    class Status(models.TextChoices):
        PENDING = 'Pending', 'pending'
        APPROVED = 'Approved', 'approved'
        REJECTED = 'Rejected', 'rejected'
        CANCELLED = 'Cancelled', 'cancelled'

    employee = models.ForeignKey(
        Employee,
        on_delete=models.SET_NULL,
        null=True,
        related_name='leave_requests'
    )
    leave_type = models.ForeignKey(
        LeaveType,
        on_delete=models.CASCADE,
        related_name='leave_requests'
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING
    )
    reason = models.TextField(null=True, blank=True)
    started_at = models.DateField()
    ended_at = models.DateField()
    created_at = models.DateField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(started_at__lte=F('ended_at')),
                name='leave_request_started_before_ended'
            )
        ]

    def __str__(self):
        return f"{self.employee} - {self.leave_type} ({self.started_at} to {self.ended_at})"


    @property
    def working_days(self):
        """
        Calculate the number of working days for this leave request.    
        """
        return calculate_working_days(self.started_at, self.ended_at)


class LeaveBalance(PublicIdModel):
    """
    Represents the remaining leave balance for an employee for a specific leave type and year.
    """
    employee = models.ForeignKey(
        Employee,
        on_delete=models.CASCADE,
        related_name='leave_balances'
    )
    leave_type = models.ForeignKey(
        LeaveType,
        on_delete=models.CASCADE,
        related_name='leave_balances'
    )
    year = models.PositiveIntegerField()
    days = models.PositiveIntegerField(help_text="Remaining days")

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['employee', 'leave_type', 'year'],
                name='unique_leave_balance_per_year'
            )
        ]

    def __str__(self):
        return f"{self.employee} - {self.leave_type} ({self.year}): {self.days} days"


class RoleLeaveAllowance(PublicIdModel):
    """
    Defines the leave allowance (number of days) for a specific role
    and a specific leave type.
    """
    role = models.ForeignKey(
        Role,
        on_delete=models.CASCADE,
        related_name='leave_allowances' 
    )
    leave_type = models.ForeignKey(
        LeaveType,
        on_delete=models.CASCADE,
        related_name='role_allowances' 
    )
    days = models.PositiveIntegerField(
        help_text="Number of days allowed for this role and leave type"
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['role', 'leave_type'],
                name='unique_role_leave_allowance'
            )
        ]

    def __str__(self):
        return f"{self.role} - {self.leave_type}: {self.days} days"