from django.urls import path
from apps.users.views import CustomLoginView, CustomLogoutView, CustomRegisterView, CustomTokenRefreshView, PasswordResetRequestView, CustomSocialLoginView
from apps.users.views.password_reset_confirm_view import PasswordResetConfirmView as CustomPasswordResetConfirmView
from apps.users.views.social_profile_setup_view import SocialProfileSetupView
from dj_rest_auth.views import PasswordChangeView, UserDetailsView


urlpatterns = [
    path('login/', CustomLoginView.as_view(), name='custom_login'),
    path('logout/', CustomLogoutView.as_view(), name='custom_logout'),
    path('register/', CustomRegisterView.as_view(), name='custom_register'),
    path('token/refresh/', CustomTokenRefreshView.as_view(), name='custom_token_refresh'),

    path('vitaly/login/', CustomSocialLoginView.as_view(), name='custom_vitaly_login'),
    path('social/login/', CustomSocialLoginView.as_view(), name='custom_social_login'),
    path('social/complete-profile/', SocialProfileSetupView.as_view(), name='social_profile_setup'),
    
    path('password/reset/', PasswordResetRequestView.as_view(), name='password_reset_request'),
    path('password/reset/confirm/', CustomPasswordResetConfirmView.as_view(), name='password_reset_confirm'),
    
    path('password/change/', PasswordChangeView.as_view(), name='rest_password_change'),
    path('user/', UserDetailsView.as_view(), name='rest_user_details'),
]
