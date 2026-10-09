from django.urls import path

from apps.sharing.views import (
    AccessAuditLogListView,
    AccessAuditLogDetailView,
)

urlpatterns = [
    path('', AccessAuditLogListView.as_view(), name='audit-log-list'),
    path('<uuid:id>/', AccessAuditLogDetailView.as_view(), name='audit-log-detail'),
]