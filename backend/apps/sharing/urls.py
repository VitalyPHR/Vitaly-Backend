from django.urls import path

from apps.sharing.views.shared_link_view import (
    SharedLinkListCreateView,
    SharedLinkDetailView,
    SharedLinkRevokeView,
)

urlpatterns = [
    path('', SharedLinkListCreateView.as_view(), name='shared-link-list-create'),
    path('<uuid:id>/', SharedLinkDetailView.as_view(), name='shared-link-detail'),
    path('<uuid:id>/revoke/', SharedLinkRevokeView.as_view(), name='shared-link-revoke'),
]