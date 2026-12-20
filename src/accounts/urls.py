from django.contrib.auth.views import LogoutView
from django.urls import path
from . import views

urlpatterns = [
    path("register/", views.register, name="register"),
    path("register/advisor/", views.register_advisor, name="register_advisor"),
    path("login/", views.LimitedLoginView.as_view(), name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("password/", views.AuditedPasswordChangeView.as_view(), name="password_change"),
    path("manage/", views.account_list, name="account_list"),
    path("manage/<int:pk>/", views.account_edit, name="account_edit"),
    path("audit/", views.audit_list, name="audit_list"),
    path("advisor-registrations/", views.advisor_registrations, name="advisor_registrations"),
    path("advisor-registrations/<int:pk>/", views.review_advisor_registration, name="advisor_review"),
]
