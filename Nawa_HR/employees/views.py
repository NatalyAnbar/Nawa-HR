from django.contrib.auth import get_user_model
from django.db import transaction
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from drf_spectacular.utils import extend_schema

from accounts import emails

from . import models, serializers
from leaves.models import RoleLeaveAllowance, LeaveBalance
from .permissions import IsAdmin, IsHR

User = get_user_model()


@extend_schema(tags=["Employees"])
class BaseEmployeeViewSet(viewsets.ModelViewSet):
    """Shared employee setup: creating an employee with their first role."""

    queryset = models.Employee.objects.select_related("user")
    # Employees are addressed by their public UUID, never the internal id
    lookup_field = "public_id"
    # POST comes with the create flow; DELETE never: employees are terminated
    http_method_names = ["get", "post", "patch", "head", "options"]

    def _safe_send_invite(self, user):
        try:
            emails.send_invite_mail(user)
        except Exception as e:
            print(f"Failed to send invite email to {user.email}: {e}")

    def create(self, request, *args, **kwargs):
        """
        Create the user account, the employee and their first role
        assignment together, then email the invite link.

        If no manager is provided in the request, it automatically assigns
        the manager of the department (based on the role's department) to the new employee.

        All three rows are saved in one transaction, so a failure leaves
        nothing behind. The email is sent only after the transaction commits.
        """

        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        employee_data = serializer.validated_data
        user_data = employee_data.pop("user")
        role = employee_data.pop("role")

        with transaction.atomic():
            # If no manager is provided, automatically assign the department's manager
            if not employee_data.get("manager"):
                department = role.department

                # Find a current employee in the same department who has a manager
                # and use their manager as the default for the new employee

                default_manager_emp = models.Employee.objects.filter(
                    assignments__ended_at__isnull=True,
                    assignments__role__department=department,
                    manager__isnull=False,
                ).first()
                manager = default_manager_emp.manager if default_manager_emp else None

            else:
                manager = employee_data.pop("manager")

            user = User.objects.create_user(**user_data)
            employee = models.Employee.objects.create(
                user=user, manager=manager, **employee_data
            )
            models.RoleAssignment.objects.create(
                employee=employee, role=role, started_at=employee.hire_date
            )

            # Initialize leave balances based on the role's allowed leave types
            role_leave_allowences = RoleLeaveAllowance.objects.filter(role=role)

            for allowance in role_leave_allowences:
                LeaveBalance.objects.get_or_create(employee=employee,
                                            leave_type=allowance.leave_type,
                                            year=employee.hire_date.year, 
                                            defaults={'days': allowance.days})
            
            transaction.on_commit(lambda: self._safe_send_invite(user))

        return Response(
            self.get_serializer(employee).data, status=status.HTTP_201_CREATED
        )


@extend_schema(tags=["Employees"])
class EmployeeViewSet(BaseEmployeeViewSet):
    """
    HR hires into regular roles, and lists, views, updates and terminates
    employees. Employees are never deleted, so their records are kept.
    """

    serializer_class = serializers.EmployeeSerializer
    permission_classes = [IsHR]

    @action(methods=["post"], detail=True)
    def terminate(self, request, public_id):
        employee = self.get_object()
        serializer = serializers.TerminateSerializer(employee, data=request.data)
        serializer.is_valid(raise_exception=True)

        with transaction.atomic():
            employee.user.is_active = False
            employee.status = models.Employee.Status.TERMINATED
            employee.termination_date = serializer.validated_data["termination_date"]

            current_role = models.RoleAssignment.objects.get(
                employee=employee, ended_at__isnull=True
            )
            current_role.ended_at = employee.termination_date

            employee.save(update_fields=["status", "termination_date"])
            employee.user.save(update_fields=["is_active"])
            current_role.save(update_fields=["ended_at"])

        return Response(
            serializers.EmployeeSerializer(employee).data, status=status.HTTP_200_OK
        )


@extend_schema(tags=["Employees"])
class AdminEmployeeViewSet(BaseEmployeeViewSet):
    """The admin hires into HR and admin roles; HR manages them afterwards."""

    serializer_class = serializers.AdminEmployeeSerializer
    permission_classes = [IsAdmin]


@extend_schema(tags=["Employees"])
class BaseRoleAssignmentViewSet(viewsets.ModelViewSet):
    """
    Records the roles employees hold over time.

    New roles are only added after an employee's latest one, so an
    employee's history never has overlapping periods. Assignments can't
    be edited or deleted: they are the employee's history.
    """

    # Every relation the serializer shows, fetched in the same query (avoids N+1)
    queryset = models.RoleAssignment.objects.select_related(
        "employee", "role__department"
    )
    # Assignments are addressed by their public UUID, never the internal id
    lookup_field = "public_id"
    # No PATCH: the overlap check only covers new assignments. No DELETE: history is kept.
    http_method_names = ["get", "post", "head", "options"]


@extend_schema(tags=["Employees"])
class RoleAssignmentViewSet(BaseRoleAssignmentViewSet):
    """HR assigns regular roles to employees."""

    serializer_class = serializers.RoleAssignmentSerializer
    permission_classes = [IsHR]


@extend_schema(tags=["Employees"])
class AdminRoleAssignmentViewSet(BaseRoleAssignmentViewSet):
    """The admin decides who holds HR and admin roles."""

    serializer_class = serializers.AdminRoleAssignmentSerializer
    permission_classes = [IsAdmin]
