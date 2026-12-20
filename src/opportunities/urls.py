from django.urls import path
from . import views

urlpatterns = [
    path("", views.OpportunityList.as_view(), name="opportunity_list"),
    path("<int:pk>/", views.OpportunityDetail.as_view(), name="opportunity_detail"),
    path("mine/", views.workspace, name="workspace"),
    path("mine/new/", views.create_opportunity, name="opportunity_create"),
    path("mine/<int:pk>/", views.edit_opportunity, name="opportunity_edit"),
    path("mine/<int:pk>/preview/", views.preview, name="opportunity_preview"),
    path("mine/<int:pk>/delete/", views.delete_opportunity, name="opportunity_delete"),
    path("mine/<int:pk>/<str:action>/", views.transition, name="opportunity_transition"),
    path("moderation/", views.moderation, name="moderation"),
    path("moderation/<int:pk>/", views.takedown, name="opportunity_takedown"),
]
