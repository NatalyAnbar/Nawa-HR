from rest_framework import permissions

from organization.models import Role

from . import models


class HasRoleAccess(permissions.BasePermission):
    """
    Allow only users whose current role gives a certain access level.

    Subclasses set ``access``. The permission follows the role assignment:
    when someone moves to a role with a different access level, their
    permissions change straight away, with nothing to update.
    """

    # Set by subclasses; with employee level
    access = Role.Access.EMPLOYEE

    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        return models.RoleAssignment.objects.filter(
            employee__user=request.user,
            role__access=self.access,
            # Only the current assignment counts, not past ones
            ended_at__isnull=True,
        ).exists()


class IsHR(HasRoleAccess):
    """Allow only HR staff: they manage employees and their role assignments."""

    message = "Only HR staff can do this."
    access = Role.Access.HR


class IsAdmin(HasRoleAccess):
    """Allow only admins: they manage the company structure and decide who is HR."""

    message = "Only admins can do this."
    access = Role.Access.ADMIN
