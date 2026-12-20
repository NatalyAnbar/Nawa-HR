from rest_framework import serializers
from rest_framework.validators import UniqueTogetherValidator

from core.serializers import PublicIdSerializer

from . import models


class DepartmentSerializer(PublicIdSerializer):
    """A department, identified by its public UUID."""

    class Meta:
        model = models.Department
        fields = ["id", "name"]


class RoleSerializer(PublicIdSerializer):
    """
    A role and the department it belongs to.

    The department is sent and shown as its public UUID; its name is
    included for display.
    """

    in_department = serializers.SlugRelatedField(
        slug_field="public_id",
        queryset=models.Department.objects.all(),
        source="department",
        write_only=True,
    )
    out_department = serializers.CharField(source="department.name", read_only=True)

    class Meta:
        model = models.Role
        fields = ["id", "name", "in_department", "out_department", "access"]
        validators = [
            UniqueTogetherValidator(
                queryset=models.Role.objects.all(),
                fields=["in_department", "name"],
                message="This department already has a role with this name.",
            ),
        ]
