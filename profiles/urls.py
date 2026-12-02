from django.urls import include, path
from rest_framework.routers import SimpleRouter
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from .views import ProfileDetailsView, ProfileLookupView, RegisterView, SavedProfileViewSet

router = SimpleRouter()
router.register("saved-profiles", SavedProfileViewSet, basename="saved-profile")

urlpatterns = [
    path("auth/register/", RegisterView.as_view(), name="register"),
    path("token/", TokenObtainPairView.as_view(), name="token_obtain_pair"),
    path("token/refresh/", TokenRefreshView.as_view(), name="token_refresh"),
    path(
        "steam/profile/<str:steam64id>/details/",
        ProfileDetailsView.as_view(),
        name="steam-profile-details",
    ),
    path(
        "steam/profile/<path:query>/",
        ProfileLookupView.as_view(),
        name="steam-profile",
    ),
    path("", include(router.urls)),
]
