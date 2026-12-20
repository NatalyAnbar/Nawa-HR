from rest_framework import serializers
from . import models
from core.serializers import PublicIdSerializer
from employees.models import Employee


class AttendanceSerializer(PublicIdSerializer):
    """
    Serializer for daily attendance records.
    - `out_employee`: displays the employee's full name (read-only).
    """

    out_employee = serializers.SerializerMethodField(
        method_name="get_full_name",
        help_text="The full name of the employee (first name + last name).",
    )

    class Meta:
        model = models.Attendance
        fields = ["id", "out_employee", "day", "check_in", "check_out"]
        read_only_fields = ["check_in", "check_out"]

    def get_full_name(self, obj):
        """Return the employee's full name."""
        user = obj.employee.user
        return f"{user.first_name} {user.last_name}"

    def validate(self, attrs):
        """
        Validate the attendance record:
        1. Ensure check-in is before check-out (if check-out is provided).
        2. Ensure there is no existing attendance record for the same employee and day.
        """
        check_in = attrs.get("check_in")
        check_out = attrs.get("check_out")
        if check_out and check_in >= check_out:
            raise serializers.ValidationError(
                "Check-in time must be before check-out time."
            )

        employee = attrs.get("in_employee")
        day = attrs.get("day")
        if models.Attendance.objects.filter(employee=employee, day=day).exists():
            raise serializers.ValidationError(
                "An attendance record already exists for this employee on this day."
            )
        return attrs
