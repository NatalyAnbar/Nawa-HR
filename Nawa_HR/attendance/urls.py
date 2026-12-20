from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()

router.register("attendance", views.AttendanceView, basename="attendance")

urlpatterns = router.urls
