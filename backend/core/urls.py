from django.contrib import admin
from django.urls import path, include
from apps.users.views import CustomLoginView, CustomLogoutView, CustomRefreshView, CustomRegisterView, CustomTokenRefreshView
from dj_rest_auth.views import PasswordResetView, PasswordResetConfirmView, PasswordChangeView, UserDetailsView
from drf_spectacular.views import SpectacularAPIView, SpectacularRedocView, SpectacularSwaggerView

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/auth/login/', CustomLoginView.as_view(), name='custom_login'),
    path('api/auth/logout/', CustomLogoutView.as_view(), name='custom_logout'),
    path('api/auth/refresh/', CustomRefreshView.as_view(), name='custom_refresh'),
    path('api/auth/register/', CustomRegisterView.as_view(), name='custom_register'),
    path('api/auth/token/refresh/', CustomTokenRefreshView.as_view(), name='custom_token_refresh'),
    path('api/auth/password/reset/', PasswordResetView.as_view(), name='rest_password_reset'),
    path('api/auth/password/reset/confirm/', PasswordResetConfirmView.as_view(), name='rest_password_reset_confirm'),
    path('api/auth/password/change/', PasswordChangeView.as_view(), name='rest_password_change'),
    path('api/auth/user/', UserDetailsView.as_view(), name='rest_user_details'),
    # abaixo estão os endpoints para documentação da API usando drf-spectacular
    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
    # Rota para a interface visual do Swagger UI
    path('api/docs/swagger/', SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),
    # Rota para a interface visual do ReDoc
    path('api/docs/redoc/', SpectacularRedocView.as_view(url_name='schema'), name='redoc'),
]