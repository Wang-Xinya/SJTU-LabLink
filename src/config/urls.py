from django.urls import include, path
from opportunities.views import HomeView

urlpatterns = [
    path("", HomeView.as_view(), name="home"),
    path("accounts/", include("accounts.urls")),
    path("", include("labs.urls")),
    path("opportunities/", include("opportunities.urls")),
    path("applications/", include("applications.urls")),
]
