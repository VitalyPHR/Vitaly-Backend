from django.urls import path
from apps.users.views.profile import (
    ProfileDetailView,
    ProfileLinkUserView,
    ProfileMeView,
    ProfileDeleteView,
    ProfileCreateView
)

urlpatterns = [
    path('', ProfileCreateView.as_view(), name="profile-create"),
    path('me/', ProfileMeView.as_view(), name='profile-me'),
    path('me/delete/', ProfileDeleteView.as_view(), name='profile-delete'),
    path('<uuid:id>/', ProfileDetailView.as_view(), name='profile-detail'),
    path('<uuid:id>/link-user/', ProfileLinkUserView.as_view(), name='profile-link-user'),
]