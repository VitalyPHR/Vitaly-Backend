from django.contrib import admin
from django.urls import path
from apps.users.views import CustomLoginView, CustomLogoutView, CustomRegisterView, CustomTokenRefreshView, PasswordResetRequestView
from apps.users.views.password_reset_confirm_view import PasswordResetConfirmView as CustomPasswordResetConfirmView
from dj_rest_auth.views import PasswordResetConfirmView, PasswordChangeView, UserDetailsView
from drf_spectacular.views import SpectacularAPIView, SpectacularRedocView, SpectacularSwaggerView

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/auth/login/', CustomLoginView.as_view(), name='custom_login'),
    path('api/auth/logout/', CustomLogoutView.as_view(), name='custom_logout'),
    path('api/auth/register/', CustomRegisterView.as_view(), name='custom_register'),
    path('api/auth/token/refresh/', CustomTokenRefreshView.as_view(), name='custom_token_refresh'),
    
    path('api/auth/password/reset/', PasswordResetRequestView.as_view(), name='password_reset_request'),
    path('api/auth/password/reset/confirm/', CustomPasswordResetConfirmView.as_view(), name='password_reset_confirm'),
    
    path('api/auth/password/change/', PasswordChangeView.as_view(), name='rest_password_change'),
    path('api/auth/user/', UserDetailsView.as_view(), name='rest_user_details'),
    
    # documentação
    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
    path('api/docs/swagger/', SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),
    path('api/docs/redoc/', SpectacularRedocView.as_view(url_name='schema'), name='redoc'),
]