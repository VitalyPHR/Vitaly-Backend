from django.contrib import admin
from django.urls import path, include
from apps.users.views import CustomLoginView, CustomLogoutView, CustomRegisterView, CustomTokenRefreshView, PasswordResetRequestView
from apps.users.views.password_reset_confirm_view import PasswordResetConfirmView as CustomPasswordResetConfirmView
from dj_rest_auth.views import PasswordChangeView, UserDetailsView
from drf_spectacular.views import SpectacularAPIView, SpectacularRedocView, SpectacularSwaggerView


urlpatterns = [
    path('admin/', admin.site.urls),
    
    # autenticação
    path('api/auth/', include('apps.users.urls')),

    # cuidadores
    path('api/caregiver/', include('apps.records.routes.caregiver.urls')),

    # dependentes
    path('api/dependents/', include('apps.records.routes.dependents.urls')),
    
    # perfis
    path('api/profiles/', include('apps.users.routes.profiles.urls')),
    
    # tratamentos
    path('api/treatments/', include('apps.treatments.routes.treatments.urls')),

    # medicaments
    path('api/medications/', include('apps.treatments.routes.medications.urls')),
    
    # vacinas
    path('api/vaccinations/', include('apps.records.routes.vaccination.urls')),
    
    # documentos médicos
    path('api/documents/', include('apps.records.routes.medicalDocuments.urls')),
    
    # emergências
    path('api/emergency/', include('apps.emergency.urls')),
    
    
    
    # documentação
    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
    path('api/docs/swagger/', SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),
    path('api/docs/redoc/', SpectacularRedocView.as_view(url_name='schema'), name='redoc'),
]