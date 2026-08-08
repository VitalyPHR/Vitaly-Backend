import hashlib
from django.utils.crypto import get_random_string
from rest_framework import status
from rest_framework.response import Response
from rest_framework.permissions import AllowAny
from dj_rest_auth.views import LoginView
from apps.users.serializers import CustomTokenObtainPairSerializer
from apps.users.models import UserDevice
from apps.sharing.models import AccessAuditLog, AuditAction
from common.services import log_audit_action
import logging

logger = logging.getLogger(__name__)

class CustomLoginView(LoginView):
    permission_classes = [AllowAny]  # Permite acesso sem autenticação
    
    def post(self, request, *args, **kwargs):
        # Gerar fingerprint
        raw_fingerprint = get_random_string(64)
        fingerprint_hash = hashlib.sha256(raw_fingerprint.encode()).hexdigest()

        # Usar o serializer customizado com o fingerprint no contexto
        self.serializer_class = CustomTokenObtainPairSerializer
        serializer = self.get_serializer(
            data=request.data,
            context={'fingerprint_hash': fingerprint_hash}
        )
        serializer.is_valid(raise_exception=True)

        # Obter dados do serializer
        user = serializer.validated_data['user']
        access_token = serializer.validated_data['access']
        refresh_token = serializer.validated_data['refresh']

        # Salvar dispositivo (opcional)
        device, created = UserDevice.objects.get_or_create(
            user=user,
            device_id=raw_fingerprint,
            defaults={
                'fingerprint_hash': fingerprint_hash,
                'user_agent': request.META.get('HTTP_USER_AGENT', ''),
                'ip_address': request.META.get('REMOTE_ADDR'),
                'is_active': True
            }
        )
        if not created:
            device.fingerprint_hash = fingerprint_hash
            device.user_agent = request.META.get('HTTP_USER_AGENT', '')
            device.ip_address = request.META.get('REMOTE_ADDR')
            device.save()

        # Construir resposta (inclui os tokens no corpo e também nos cookies)
        response = Response(
            {
                'user': {
                    'id': str(user.id),
                    'email': user.email,
                    'role': user.role,
                }
            },
            status=status.HTTP_200_OK
        )

        # Configurar cookies com HttpOnly, Secure, SameSite, Path
        secure = not request.is_secure()  # ou use DEBUG
        response.set_cookie(
            'vitaly_access',
            access_token,
            httponly=True,
            secure=secure,
            samesite='Lax',
            path='/api'
        )
        response.set_cookie(
            'vitaly_refresh',
            refresh_token,
            httponly=True,
            secure=secure,
            samesite='Lax',
            path='/api'
        )
        response.set_cookie(
            'vitaly_fingerprint',
            raw_fingerprint,
            httponly=True,
            secure=secure,
            samesite='Lax',
            path='/'
        )

        # Log de login
        log_audit_action(
            acting_user=user,
            action=AuditAction.VISUALIZACAO,
            resource_type='AUTH',
            resource_id=user.id,
            request=request
        )

        return response