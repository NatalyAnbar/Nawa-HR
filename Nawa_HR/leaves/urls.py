from django.urls import path
from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register("leave_type", views.LeaveTypeViewSet, basename="leavetype")
router.register(
    "role_leave_allowance",
    views.RoleLeaveAllowanceViewSet,
    basename="roleleaveallowance",
)
router.register("leave_request", views.LeaveRequestViewSet, basename="leaverequest")
router.register("leave_balance", views.LeaveBalanceViewSet, basename="leavebalance")

urlpatterns = router.urls
