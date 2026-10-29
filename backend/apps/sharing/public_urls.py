from django.urls import path
from apps.sharing.views.public_shared_link_view import PublicSharedLinkView


urlpatterns = [
    path('shared/<str:token>/', PublicSharedLinkView.as_view(), name='public-shared-link'),
]