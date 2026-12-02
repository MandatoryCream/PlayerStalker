from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path
from django.views.generic import TemplateView
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

urlpatterns = [
    path(
        "",
        TemplateView.as_view(template_name="profiles/index.html"),
        name="home",
    ),
    path("admin/", admin.site.urls),
    path("api/", include("profiles.urls")),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path(
        "api/docs/",
        SpectacularSwaggerView.as_view(url_name="schema"),
        name="swagger-ui",
    ),
    path("health/", lambda request: JsonResponse({"status": "ok"}), name="health"),
]
