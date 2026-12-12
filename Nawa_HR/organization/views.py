from rest_framework import viewsets
from drf_spectacular.utils import extend_schema

from employees.permissions import IsAdmin, IsHR

from . import models, serializers


@extend_schema(tags=["Organization"])
class DepartmentViewSet(viewsets.ModelViewSet):
    """
    HR creates, lists, views and renames departments.

    Departments are never deleted, since roles and their history point
    to them.
    """

    queryset = models.Department.objects.all()
    serializer_class = serializers.DepartmentSerializer
    permission_classes = [IsAdmin]
    # Departments are addressed by their public UUID, never the internal id
    lookup_field = "public_id"
    # No DELETE: departments are never deleted
    http_method_names = ["get", "post", "patch", "head", "options"]


@extend_schema(tags=["Organization"])
class RoleViewSet(viewsets.ModelViewSet):
    """
    HR creates, lists, views and updates roles.

    Roles are never deleted, since role assignments keep employees'
    history in them.
    """

    queryset = models.Role.objects.select_related("department")
    serializer_class = serializers.RoleSerializer
    # Roles are addressed by their public UUID, never the internal id
    lookup_field = "public_id"
    # No DELETE: roles are never deleted
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_permissions(self):
        # HR reads roles to hire into them; only the admin changes them
        if self.action in ("list", "retrieve"):
            return [(IsHR | IsAdmin)()]
        return [IsAdmin()]
