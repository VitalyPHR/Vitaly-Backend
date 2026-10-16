from django.urls import path
from apps.records.views.caregiver import (
    CaregiverInviteView,
    CaregiverAcceptView,
    CaregiverRevokeView,
    CaregiverListView,
    MyDependentsListView,
    CaregiverInviteInfoView, 
    MyInvitesView, 
)

urlpatterns = [
    path('invite/', CaregiverInviteView.as_view(), name='caregiver-invite'),
    path('accept/<str:invite_token>/', CaregiverAcceptView.as_view(), name='caregiver-accept'),
    path('revoke/<uuid:id>/', CaregiverRevokeView.as_view(), name='caregiver-revoke'),
    path('<uuid:profile_id>/caregivers/', CaregiverListView.as_view(), name='caregiver-list'),
    
    path('invite-info/<str:invite_token>/', CaregiverInviteInfoView.as_view(), name='caregiver-invite-info'),
    path('my-invites/', MyInvitesView.as_view(), name='caregiver-my-invites'),
    
    path('my-dependents/', MyDependentsListView.as_view(), name='my-dependents'),
]