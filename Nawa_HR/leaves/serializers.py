from rest_framework import serializers
from leaves.utils import calculate_working_days
from core.serializers import PublicIdSerializer
from leaves import models
from employees.models import Employee
from organization.models import Role


class LeaveTypeSerializer(PublicIdSerializer):
    """Serializer for leave types (Annual, Sick)."""

    class Meta:
        model = models.LeaveType
        fields = ["id", "name", "is_paid"]


class LeaveRequestSerializer(PublicIdSerializer):
    """
    Serializer for leave requests.
    The employee field is read-only and will be populated from the authenticated user.
    """

    employee = serializers.CharField(source="employee.user.email", read_only=True)

    in_leave_type = serializers.SlugRelatedField(
        slug_field="public_id",
        queryset=models.LeaveType.objects.all(),
        source="leave_type",
        write_only=True,
    )
    out_leave_type = serializers.CharField(source="leave_type.name", read_only=True)

    reason = serializers.CharField(required=False, allow_blank=True)

    class Meta:
        model = models.LeaveRequest
        fields = [
            "id",
            "employee",
            "in_leave_type",
            "out_leave_type",
            "status",
            "reason",
            "started_at",
            "ended_at",
            "working_days",
            "created_at",
        ]
        read_only_fields = ["status", "created_at"]

    def validate(self, attrs):
        """
        Validate the leave request:
        1. Ensure the start date is before or equal to the end date.
        2. Ensure the employee has enough leave balance for the requested days (accounting for pending requests).
        3. Ensure there is no overlapping leave request (pending or approved) for the same period.
        """
        # 1. Validate that start date is before or equal to end date
        if attrs["started_at"] > attrs["ended_at"]:
            raise serializers.ValidationError(
                "Start date must be before or equal to end date."
            )

        # Get the employee from the authenticated user
        employee = self.context["request"].user.employee

        # 2. Validate leave balance
        # Sum the days of all pending leave requests for this employee and leave type
        pending_requests = models.LeaveRequest.objects.filter(
            employee=employee,
            leave_type=attrs["leave_type"],
            status=models.LeaveRequest.Status.PENDING,
        )
        pending_days = sum(request.working_days for request in pending_requests)

        # Get the current leave balance for this employee and leave type
        leave_balance = models.LeaveBalance.objects.filter(
            employee=employee, leave_type=attrs["leave_type"]
        ).first()

        if not leave_balance:
            raise serializers.ValidationError(
                "No leave balance found for this employee and leave type."
            )

        # Calculate total requested days (pending + new request)
        requested_days = calculate_working_days(attrs["started_at"], attrs["ended_at"])
        total_requested = pending_days + requested_days

        if total_requested > leave_balance.days:
            raise serializers.ValidationError(
                "Insufficient leave balance for this request."
            )

        # 3. Validate overlapping leave requests
        # Check for any existing pending or approved requests that overlap with the new request
        overlapping_requests = models.LeaveRequest.objects.filter(
            employee=employee,
            status__in=[
                models.LeaveRequest.Status.PENDING,
                models.LeaveRequest.Status.APPROVED,
            ],
            started_at__lte=attrs["ended_at"],
            ended_at__gte=attrs["started_at"],
        )

        if overlapping_requests.exists():
            raise serializers.ValidationError(
                "There is an overlapping leave request for this period."
            )

        return attrs


class LeaveBalanceSerializer(PublicIdSerializer):
    """
    Serializer for employee leave balances.
    Ensures no duplicate balance exists for the same employee, leave type, and year.
    """

    in_employee = serializers.SlugRelatedField(
        slug_field="public_id",
        queryset=Employee.objects.all(),
        source="employee",
        write_only=True,
    )
    out_employee = serializers.CharField(source="employee.user.email", read_only=True)

    in_leave_type = serializers.SlugRelatedField(
        slug_field="public_id",
        queryset=models.LeaveType.objects.all(),
        source="leave_type",
        write_only=True,
    )
    out_leave_type = serializers.CharField(source="leave_type.name", read_only=True)

    class Meta:
        model = models.LeaveBalance
        fields = [
            "id",
            "in_employee",
            "out_employee",
            "in_leave_type",
            "out_leave_type",
            "year",
            "days",
        ]

    def validate(self, attrs):
        """
        Prevent duplicate leave balance entries.
        """
        if models.LeaveBalance.objects.filter(
            employee=attrs["employee"],
            leave_type=attrs["leave_type"],
            year=attrs["year"],
        ).exists():
            raise serializers.ValidationError(
                "Leave balance already exists for this employee, leave type, and year."
            )
        return attrs


class RoleLeaveAllowanceSerializer(PublicIdSerializer):
    """
    Serializer for role-based leave allowances.
    Ensures no duplicate allowance exists for the same role and leave type.
    """

    in_role = serializers.SlugRelatedField(
        slug_field="public_id",
        queryset=Role.objects.all(),
        source="role",
        write_only=True,
    )
    out_role = serializers.CharField(source="role.name", read_only=True)

    in_leave_type = serializers.SlugRelatedField(
        slug_field="public_id",
        queryset=models.LeaveType.objects.all(),
        source="leave_type",
        write_only=True,
    )
    out_leave_type = serializers.CharField(source="leave_type.name", read_only=True)

    class Meta:
        model = models.RoleLeaveAllowance
        fields = [
            "id",
            "in_role",
            "out_role",
            "in_leave_type",
            "out_leave_type",
            "days",
        ]

    def validate(self, attrs):
        """
        Prevent duplicate leave allowance entries.
        """
        if models.RoleLeaveAllowance.objects.filter(
            role=attrs["role"], leave_type=attrs["leave_type"]
        ).exists():
            raise serializers.ValidationError(
                "Role leave allowance already exists for this role and leave type."
            )
        return attrs
