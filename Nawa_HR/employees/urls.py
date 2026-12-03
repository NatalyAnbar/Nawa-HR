from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()

router.register("employees", views.EmployeeViewSet, basename="employee")
router.register(
    "admin/employees", views.AdminEmployeeViewSet, basename="admin-employee"
)

router.register("role-assignments", views.RoleAssignmentViewSet, basename="assignment")
router.register(
    "admin-assignments", views.AdminRoleAssignmentViewSet, basename="admin-assignment"
)

urlpatterns = router.urls
