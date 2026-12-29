from django.urls import path

from . import views

urlpatterns = [
    path("", views.my_applications, name="my_applications"),
    path("review/", views.review_applications, name="review_applications"),
    path("audit/", views.application_audit, name="application_audit"),
    path("<int:pk>/transition/", views.application_transition, name="application_transition"),
    path("<int:pk>/", views.application_detail, name="application_detail"),
    path("<int:pk>/pdf/", views.download_pdf, name="application_pdf"),
    path("opportunity/<int:pk>/apply/", views.apply_to_opportunity, name="apply_to_opportunity"),
]
