from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularRedocView, SpectacularSwaggerView

urlpatterns = [
    path("admin/", admin.site.urls),
    # OpenAPI Documentation
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    path("api/redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
    # Versioned API v1
    path("api/v1/auth/", include("apps.accounts.urls")),
    path("api/v1/plans/", include("apps.plans.urls")),
    path("api/v1/billing/", include("apps.billing.urls")),
    path("api/v1/students/", include("apps.students.urls")),
    path("api/v1/planning/", include("apps.planning.urls")),
    path("api/v1/support/", include("apps.support.urls")),
    path("api/v1/tickets/", include("apps.tickets.urls")),
    path("api/v1/announcements/", include("apps.announcements.urls")),
    path("api/v1/notifications/", include("apps.notifications.urls")),
    path("api/v1/reports/", include("apps.reports.urls")),
]