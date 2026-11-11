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
from apps.users.models import Profile

logger = logging.getLogger(__name__)

class CustomLoginView(LoginView):
    permission_classes = [AllowAny]  # Permite acesso sem autenticação
    
    def get_serializer_context(self):
        return super().get_serializer_context()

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

        # Autenticação bem-sucedida
        user = serializer.user
        # Obter tokens (já gerados pelo serializer)
        access_token = serializer.validated_data.get('access')
        refresh_token = serializer.validated_data.get('refresh')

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

        # ✅ CORRIGIDO: secure = True em HTTPS (produção)
        secure = self.request.is_secure()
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

        # ⚠️ Nota: Fingerprint em cookie não-HttpOnly é por design (frontend precisa ler)
        # Para melhorar: considere validação de fingerprint via header customizado
        response.set_cookie(
            'vitaly_fingerprint',
            raw_fingerprint,
            httponly=True,
            secure=secure,
            samesite='Lax',
            path='/'
        )

        # Log de login
        titular = (
            Profile.objects
            .filter(owner_user=user, profile_type='TITULAR')
            .first()
        )
        log_audit_action(
            acting_user=user,
            profile=titular,
            action=AuditAction.LOGIN,
            resource_type='AUTH',
            resource_id=user.id,
            request=request,
        )

        return response
