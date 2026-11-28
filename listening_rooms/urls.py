from rest_framework.routers import SimpleRouter

from .views import RoomViewSet

router = SimpleRouter(use_regex_path=False)
router.register("", RoomViewSet, basename="listening-room")
urlpatterns = router.urls
