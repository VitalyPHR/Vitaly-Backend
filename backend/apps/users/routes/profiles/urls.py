from django.urls import path
from apps.users.views.profile import (
    ProfileDetailView,
    ProfileLinkUserView,
    ProfileMeView,
)

urlpatterns = [
    path('me/', ProfileMeView.as_view(), name='profile-me'),
    path('<uuid:id>/', ProfileDetailView.as_view(), name='profile-detail'),
    path('<uuid:id>/link-user/', ProfileLinkUserView.as_view(), name='profile-link-user'),
]