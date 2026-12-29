from django.urls import path
from . import views

urlpatterns = [
    path("advisors/", views.AdvisorList.as_view(), name="advisor_list"),
    path("advisors/<int:pk>/", views.AdvisorDetail.as_view(), name="advisor_detail"),
    path("labs/", views.LabList.as_view(), name="lab_list"),
    path("labs/<int:pk>/", views.LabDetail.as_view(), name="lab_detail"),
    path("workspace/profile/", views.edit_advisor, name="advisor_edit"),
    path("workspace/avatar/", views.edit_avatar, name="avatar_edit"),
    path("workspace/lab/", views.edit_lab, name="lab_edit"),
]
