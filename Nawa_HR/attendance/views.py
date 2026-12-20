from rest_framework import viewsets, mixins, permissions, status
from rest_framework.decorators import action
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from . import serializers, models


class AttendanceView(mixins.ListModelMixin,
        mixins.RetrieveModelMixin,
        viewsets.GenericViewSet,):
    """
    ViewSet for managing employee attendance records.
    - Employees can check in and check out once per day.
    - Employees can only see their own attendance records.
    """
    serializer_class = serializers.AttendanceSerializer
    permission_classes = [permissions.IsAuthenticated]
    lookup_field = 'public_id'

    def get_queryset(self):
        """
        Return only the attendance records belonging to the logged-in employee.
        """
        return models.Attendance.objects.filter(employee__user=self.request.user)

    @action(methods=['post'], detail=False)
    def check_in(self, request, public_id=None):
        """
        Record a check-in for the logged-in employee for today.
        - The check-in time is set by the server (current time).
        - Prevents duplicate check-ins on the same day.
        """
        now = timezone.now()
        today = now.date()

        if models.Attendance.objects.filter(
            employee=request.user.employee, day=today
        ).exists():
            raise ValidationError("You have already checked in today.")

        attendance = models.Attendance.objects.create(
            employee=request.user.employee,
            day=today,
            check_in=now.time(),
            check_out=None
        )

        return Response(
            self.get_serializer(attendance).data,
            status=status.HTTP_201_CREATED
        )

    @action(methods=['post'], detail=True)
    def check_out(self, request, public_id=None):
        """
        Record a check-out for an existing attendance record.
        - The check-out time is set by the server (current time).
        - Prevents duplicate check-outs.
        """
        attendance = self.get_object()
        now = timezone.now()

        if attendance.check_out:
            raise ValidationError("You have already checked out for this day.")

        attendance.check_out = now.time()
        attendance.save(update_fields=['check_out'])

        return Response(
            self.get_serializer(attendance).data,
            status=status.HTTP_200_OK
        )