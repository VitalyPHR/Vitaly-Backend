from django.urls import path
from apps.records.views.caregiver import (
    CaregiverInviteView,
    CaregiverAcceptView,
    CaregiverRevokeView,
    CaregiverListView,
    MyDependentsListView,
)

urlpatterns = [
    path('caregiver/invite/', CaregiverInviteView.as_view(), name='caregiver-invite'),
    path('caregiver/accept/<str:invite_token>/', CaregiverAcceptView.as_view(), name='caregiver-accept'),
    path('caregiver/revoke/<uuid:id>/', CaregiverRevokeView.as_view(), name='caregiver-revoke'),
    path('profiles/<uuid:profile_id>/caregivers/', CaregiverListView.as_view(), name='caregiver-list'),
    path('caregiver/my-dependents/', MyDependentsListView.as_view(), name='my-dependents'),
]