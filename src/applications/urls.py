from django.urls import path

from . import views

urlpatterns = [
    path("", views.my_applications, name="my_applications"),
    path("<int:pk>/", views.application_detail, name="application_detail"),
    path("opportunity/<int:pk>/apply/", views.apply_to_opportunity, name="apply_to_opportunity"),
]
