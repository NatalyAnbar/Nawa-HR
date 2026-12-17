from rest_framework import viewsets, permissions, status
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.exceptions import PermissionDenied
from django.db.models import F
from rest_framework.response import Response
from django.db import transaction
from . import serializers, models
from employees.models import RoleAssignment
from employees.permissions import IsHR
from organization.models import Role
from . import emails


class LeaveTypeViewSet(viewsets.ModelViewSet):
    """
    ViewSet for managing leave types (Annual, Sick).
    Only HR can create, update, or delete leave types.
    """
    queryset = models.LeaveType.objects.all()
    serializer_class = serializers.LeaveTypeSerializer
    permission_classes = [IsHR]
    lookup_field = 'public_id'


class LeaveRequestViewSet(viewsets.ModelViewSet):
    """
    ViewSet for managing leave requests.
    - Employees can create and view their own requests.
    - Managers can view and approve/reject requests of their direct reports.
    - HR can view all requests.
    """
    queryset = models.LeaveRequest.objects.all()
    serializer_class = serializers.LeaveRequestSerializer
    permission_classes = [permissions.IsAuthenticated]
    lookup_field = 'public_id'

    def get_queryset(self):
        """
        Filter leave requests based on the user's role:
        - HR: see all requests.
        - Manager: see requests of their direct reports.
        - Employee: see their own requests.
        """
        user = self.request.user

        # HR sees all requests
        if RoleAssignment.objects.filter(
            employee__user=user,
            role__access=Role.Access.HR,
            ended_at__isnull=True
        ).exists():
            return models.LeaveRequest.objects.all()

        # Manager sees requests of their direct reports
        if RoleAssignment.objects.filter(
            employee__user=user,
            role__name='Manager',
            ended_at__isnull=True
        ).exists():
            return models.LeaveRequest.objects.filter(
                employee__manager=user.employee
            )

        # Regular employee sees their own requests
        return models.LeaveRequest.objects.filter(employee=user.employee)


    def perform_create(self, serializer):
        """
        Automatically assign the logged-in employee as the requester.
        """
        serializer.save(employee=self.request.user.employee)


    @action(methods=['post'], detail=True)
    def approve(self, request, public_id=None):
        """
        Approve a leave request.
        Only the direct manager of the requesting employee can approve.
        Sends an approval email to the employee after the transaction commits.
        """
        leave_request = self.get_object()
        employee = leave_request.employee
        request_days = leave_request.working_days
        leave_type = leave_request.leave_type

        with transaction.atomic():
            
            # Only pending requests can be approved
            if leave_request.status != models.LeaveRequest.Status.PENDING:
                raise ValidationError("Only pending leave requests can be approved.")
        
            # Ensure the logged-in user is the direct manager
            if employee.manager != self.request.user.employee:
                raise PermissionDenied("You are not the direct manager of this employee.")

            leave_request.status = models.LeaveRequest.Status.APPROVED
            leave_request.save(update_fields=['status'])

            # Deduct the requested days from the employee's leave balance
            models.LeaveBalance.objects.filter(
                employee=employee,
                leave_type=leave_type
            ).update(days=F('days') - request_days)

            # Send the email only after the transaction commits successfully
            transaction.on_commit(lambda: emails.send_leave_approval_email(employee.user.email,
                                                                           leave_type,
                                                                           leave_request.started_at,
                                                                           leave_request.ended_at,
                                                                           request_days))

        return Response(
            self.get_serializer(leave_request).data,
            status=status.HTTP_200_OK
        )


    @action(methods=['post'], detail=True)
    def reject(self, request, public_id=None):
        """
        Reject a leave request.
        Only the direct manager of the requesting employee can reject.
        Sends a rejection email to the employee.
        """
        leave_request = self.get_object()
        employee = leave_request.employee

        # Only pending requests can be rejected
        if leave_request.status != models.LeaveRequest.Status.PENDING:
            raise ValidationError("Only pending leave requests can be rejected.")

        # Ensure the logged-in user is the direct manager
        if employee.manager != self.request.user.employee:
            raise PermissionDenied("You are not the direct manager of this employee.")

        leave_request.status = models.LeaveRequest.Status.REJECTED
        leave_request.save(update_fields=['status'])

        # Send the rejection email directly 
        emails.send_leave_rejection_email(employee.user.email,
                                            leave_request.leave_type,
                                            leave_request.started_at,
                                            leave_request.ended_at,
                                            leave_request.working_days)

        return Response(
            self.get_serializer(leave_request).data,
            status=status.HTTP_200_OK
        )


    @action(methods=['post'], detail=True)
    def cancel(self, request, public_id=None):
        """
        Cancel a leave request.
        Only the employee who created the request can cancel it, and only if it's still pending.
        """
        leave_request = self.get_object()
        employee = self.request.user.employee

        # Only pending requests can be cancelled
        if leave_request.status != models.LeaveRequest.Status.PENDING:
            raise ValidationError("Only pending leave requests can be cancelled.")

        # Only the owner can cancel their own request
        if leave_request.employee != employee:
            raise PermissionDenied("You can only cancel your own leave requests.")

        leave_request.status = models.LeaveRequest.Status.CANCELLED
        leave_request.save(update_fields=['status'])

        # Send the canellation email directly 
        emails.send_leave_cancellation_email(employee.user.email,
                                            leave_request.leave_type,
                                            leave_request.started_at,
                                            leave_request.ended_at,
                                            leave_request.working_days)

        return Response(
            self.get_serializer(leave_request).data,
            status=status.HTTP_200_OK
        )

        
class LeaveBalanceViewSet(viewsets.ModelViewSet):
    """
    ViewSet for managing employee leave balances.
    - HR sees all balances.
    - Employees see only their own balance.
    """
    queryset = models.LeaveBalance.objects.all()
    serializer_class = serializers.LeaveBalanceSerializer
    permission_classes = [permissions.IsAuthenticated]
    lookup_field = 'public_id'

    def get_queryset(self):
        """
        Filter leave balances based on the user's role:
        - HR: see all balances.
        - Others: see only their own balance.
        """
        user = self.request.user

        if RoleAssignment.objects.filter(
            employee__user=user,
            role__access=Role.Access.HR,
            ended_at__isnull=True
        ).exists():
            return models.LeaveBalance.objects.all()

        return models.LeaveBalance.objects.filter(employee=user.employee)


class RoleLeaveAllowanceViewSet(viewsets.ModelViewSet):
    """
    ViewSet for managing role-based leave allowances.
    Only HR can create, update, or delete allowances.
    """
    queryset = models.RoleLeaveAllowance.objects.all()
    serializer_class = serializers.RoleLeaveAllowanceSerializer
    permission_classes = [IsHR]
    lookup_field = 'public_id'