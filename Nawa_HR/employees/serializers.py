from django.utils import timezone
from rest_framework import serializers

from accounts.serializers import UserSerializer
from core.serializers import PublicIdSerializer

from . import models

# Who can hand out what
REGULAR_ROLES = [models.Role.Access.EMPLOYEE]
SENSITIVE_ROLES = [models.Role.Access.HR, models.Role.Access.ADMIN]


class TerminateSerializer(serializers.ModelSerializer):
    """
    Input for ending someone's employment.

    HR gives the last working day. It can't be in the future, or before
    the employee was hired.
    """

    class Meta:
        model = models.Employee
        fields = ["termination_date"]
        extra_kwargs = {
            # The model allows an empty date (active employees), but terminating needs one
            "termination_date": {"required": True, "allow_null": False},
        }

    def validate_termination_date(self, value):
        """Check the date against today and the employee's hire date."""
        if value > timezone.localdate():
            raise serializers.ValidationError(
                "The termination date can't be in the future."
            )
        # self.instance is the employee being terminated, passed in by the view
        if value <= self.instance.hire_date:
            raise serializers.ValidationError(
                "The termination date can't be before the hire date."
            )
        return value

    def validate(self, attrs):
        """Refuse to terminate someone who has already left."""
        if self.instance.status == models.Employee.Status.TERMINATED:
            raise serializers.ValidationError("This employee is already terminated.")
        return attrs


class BaseEmployeeSerializer(PublicIdSerializer):
    """
    An employee: the person's account details and their employment record.

    The employee is identified by ``public_id``, shown to clients as ``id``.
    ``role`` is only used on creation, to open the employee's first role
    assignment; it isn't stored on the employee.
    """

    input_manager = serializers.SlugRelatedField(
        slug_field="public_id",
        queryset=models.Employee.objects.all(),
        source='manager',
        write_only=True,
        required=False,
    )

    output_manager = serializers.CharField(source="manager.user.email", read_only=True)

    # Read-only for now: creating the user and employee together comes next
    user = UserSerializer()

    termination_date = serializers.DateField(default=None)

    role = serializers.SlugRelatedField(
        slug_field="public_id", queryset=models.Role.objects.all(), write_only=True
    )

    current_role = serializers.SerializerMethodField()

    class Meta:
        model = models.Employee
        fields = [
            "id",
            "input_manager",
            "output_manager",
            "user",
            "status",
            "employment_type",
            "hire_date",
            "termination_date",
            "role",
            "current_role",
        ]
        # Changed only through the terminate endpoint
        read_only_fields = ["status", "termination_date"]

    def get_current_role(self, obj):
        if curr_role := models.RoleAssignment.objects.filter(
            employee=obj, ended_at__isnull=True
        ).first():
            return {
                "role": curr_role.role.name,
                "department": curr_role.role.department.name,
            }
        return None

    def validate_role(self, value):
        if value.access not in self.assignable_access:
            raise serializers.ValidationError(
                "This kind of role can't be assigned here."
            )
        return value

    def validate(self, attrs):
        """Prevent an employee from being assigned as their own manager."""

        # Get the employee's ID: from the instance (update) or from the payload (create)
        employee_id = self.instance.id if self.instance else None

        if attrs.get("manager") and employee_id and attrs["manager"].id == employee_id:
            raise serializers.ValidationError(
                "An employee cannot be their own manager."
            )
        return attrs


class EmployeeSerializer(BaseEmployeeSerializer):
    """Used by HR: hires into regular roles only."""

    assignable_access = REGULAR_ROLES


class AdminEmployeeSerializer(BaseEmployeeSerializer):
    """Used by the admin: hires into HR and admin roles only."""

    assignable_access = SENSITIVE_ROLES


class BaseRoleAssignmentSerializer(PublicIdSerializer):
    """
    A period during which an employee held a role.

    The employee and role are sent and shown as their public UUIDs; the
    role and department names are included for display.
    """

    in_employee = serializers.SlugRelatedField(
        slug_field="public_id",
        queryset=models.Employee.objects.all(),
        source="employee",
        write_only=True
    )
    out_employee = serializers.CharField(source="employee.user.email", read_only=True)

    role = serializers.SlugRelatedField(
        slug_field="public_id",
        queryset=models.Role.objects.all(),
        write_only=True
    )
    role_name = serializers.CharField(source="role.name", read_only=True)

    department_name = serializers.CharField(
        source="role.department.name", read_only=True
    )

    class Meta:
        model = models.RoleAssignment
        fields = [
            "id",
            "in_employee",
            "out_employee",
            "role",
            "role_name",
            "department_name",
            "started_at",
            "ended_at",
        ]

    def validate(self, attrs):
        """
        Check who may be assigned, then the period.

        Each endpoint hands out only certain kinds of role, and nobody can
        change their own role. A new role must start after the employee's
        latest one, so an employee's roles never overlap.
        """
        if attrs["role"].access not in self.assignable_access:
            raise serializers.ValidationError(
                {"role": "This kind of role can't be assigned here."}
            )

        # The view puts the request in the context
        if attrs["employee"].user_id == self.context["request"].user.id:
            raise serializers.ValidationError(
                {"employee": "You can't change your own role."}
            )

        ended_at = attrs.get("ended_at")
        if ended_at is not None and ended_at <= attrs["started_at"]:
            raise serializers.ValidationError(
                {"ended_at": "A role must end after the day it started."}
            )

        latest = attrs["employee"].assignments.order_by("-started_at").first()
        if latest and (
            latest.ended_at is None or attrs["started_at"] < latest.ended_at
        ):
            raise serializers.ValidationError(
                "A new role must start after the current one has ended."
            )
        return attrs


class RoleAssignmentSerializer(BaseRoleAssignmentSerializer):
    assignable_access = REGULAR_ROLES


class AdminRoleAssignmentSerializer(BaseRoleAssignmentSerializer):
    assignable_access = SENSITIVE_ROLES
