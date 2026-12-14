from rest_framework import serializers
from core.serializers import PublicIdSerializer
from leaves import models
from employees.models import Employee
from organization.models import Role


class LeaveTypeSerializer(PublicIdSerializer):
    """Serializer for leave types (Annual, Sick)."""
    class Meta:
        model = models.LeaveType
        fields = ['name', 'max_days_per_year', 'is_paid']


class LeaveRequestSerializer(PublicIdSerializer):
    """
    Serializer for leave requests.
    The employee field is read-only and will be populated from the authenticated user.
    """
    employee = serializers.SlugRelatedField(
        slug_field='public_id',
        read_only=True
    )
    leave_type = serializers.SlugRelatedField(
        slug_field='public_id',
        queryset=models.LeaveType.objects.all()
    )
    reason = serializers.CharField(required=False, allow_blank=True)

    class Meta:
        model = models.LeaveRequest
        fields = ['employee', 'leave_type', 'status', 'reason', 'started_at', 'ended_at', 'days', 'created_at']
        read_only_fields = ['status', 'created_at']

    def validate(self, attrs):
        """
        Validate that the start date is before or equal to the end date,
        Validate the leave request:
        1. Ensure the employee has enough leave balance for the requested days.
        2. Account for pending leave requests to prevent over-requesting.
        """

        if attrs['started_at'] > attrs['ended_at']:
            raise serializers.ValidationError("Start date must be before or equal to end date.")

        # Get the employee from the authenticated user
        employee = self.context['request'].user.employee

        # Sum the days of all pending leave requests for this employee and leave type
        pending_requests = models.LeaveRequest.objects.filter(
            employee=employee,
            leave_type=attrs['leave_type'],
            status=models.LeaveRequest.Status.PENDING
        )
        pending_days = sum(request.days for request in pending_requests)

        # Get the current leave balance for this employee and leave type
        leave_balance = models.LeaveBalance.objects.filter(
            employee=employee,
            leave_type=attrs['leave_type']
        ).first()

        # If no balance exists, raise an error
        if not leave_balance:
            raise serializers.ValidationError(
                "No leave balance found for this employee and leave type."
            )

        # Calculate the total requested days (pending + new request)
        total_requested = pending_days + attrs['days']

        # If the total requested days exceed the available balance, reject the request
        if total_requested > leave_balance.days:
            raise serializers.ValidationError(
                "Insufficient leave balance for this request."
            )

        return attrs



        def validate(self, attrs):


        return attrs


class LeaveBalanceSerializer(PublicIdSerializer):
    """
    Serializer for employee leave balances.
    Ensures no duplicate balance exists for the same employee, leave type, and year.
    """
    employee = serializers.SlugRelatedField(
        slug_field='public_id',
        queryset=Employee.objects.all()
    )
    leave_type = serializers.SlugRelatedField(
        slug_field='public_id',
        queryset=models.LeaveType.objects.all()
    )

    class Meta:
        model = models.LeaveBalance
        fields = ['employee', 'leave_type', 'year', 'days']

    def validate(self, attrs):
        """
        Prevent duplicate leave balance entries.
        """
        if models.LeaveBalance.objects.filter(
            employee=attrs['employee'],
            leave_type=attrs['leave_type'],
            year=attrs['year']
        ).exists():
            raise serializers.ValidationError("Leave balance already exists for this employee, leave type, and year.")
        return attrs


class RoleLeaveAllowanceSerializer(PublicIdSerializer):
    """
    Serializer for role-based leave allowances.
    Ensures no duplicate allowance exists for the same role and leave type.
    """
    role = serializers.SlugRelatedField(
        slug_field='public_id',
        queryset=Role.objects.all()
    )
    leave_type = serializers.SlugRelatedField(
        slug_field='public_id',
        queryset=models.LeaveType.objects.all()
    )

    class Meta:
        model = models.RoleLeaveAllowance
        fields = ['role', 'leave_type', 'days']

    def validate(self, attrs):
        """
        Prevent duplicate leave allowance entries.
        """
        if models.RoleLeaveAllowance.objects.filter(
            role=attrs['role'],
            leave_type=attrs['leave_type']
        ).exists():
            raise serializers.ValidationError("Role leave allowance already exists for this role and leave type.")
        return attrs