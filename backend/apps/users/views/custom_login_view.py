import hashlib
from django.utils.crypto import get_random_string
from rest_framework import status
from rest_framework.response import Response
from dj_rest_auth.views import LoginView
from apps.users.serializers import CustomTokenObtainPairSerializer
from apps.users.models import UserDevice
from apps.sharing.models import AccessAuditLog, AuditAction
import logging

logger = logging.getLogger(__name__)

class CustomLoginView(LoginView):
    def get_serializer_context(self):
        # Precisamos gerar o fingerprint e hash antes da validação do serializer
        # Como o login é feito via POST, podemos sobrescrever o método post
        return super().get_serializer_context()

    def post(self, request, *args, **kwargs):
        # Gerar fingerprint
        raw_fingerprint = get_random_string(64)
        fingerprint_hash = hashlib.sha256(raw_fingerprint.encode()).hexdigest()

        # Injetar fingerprint_hash no contexto do serializer
        self.serializer_class = CustomTokenObtainPairSerializer
        serializer = self.get_serializer(data=request.data, context={'fingerprint_hash': fingerprint_hash})
        serializer.is_valid(raise_exception=True)

        # Autenticação bem-sucedida (o serializer já retorna o token em `validated_data`)
        user = serializer.validated_data['user']
        # Obter tokens (já gerados pelo serializer)
        access_token = serializer.validated_data.get('access')
        refresh_token = serializer.validated_data.get('refresh')

        # Salvar dispositivo
        device, created = UserDevice.objects.get_or_create(
            user=user,
            device_id=raw_fingerprint,  # usamos o raw como device_id (pode ser gerado um UUID separado)
            defaults={
                'fingerprint_hash': fingerprint_hash,
                'user_agent': request.META.get('HTTP_USER_AGENT', ''),
                'ip_address': request.META.get('REMOTE_ADDR'),
                'is_active': True
            }
        )
        if not created:
            # Atualizar last_used e hash se mudar
            device.fingerprint_hash = fingerprint_hash
            device.user_agent = request.META.get('HTTP_USER_AGENT', '')
            device.ip_address = request.META.get('REMOTE_ADDR')
            device.save()

        # Construir resposta (semelhante ao LoginView original)
        response = Response(
            {
                'access': access_token,
                'refresh': refresh_token,
                'user': {
                    'id': str(user.id),
                    'email': user.email,
                    'role': user.role,
                }
            },
            status=status.HTTP_200_OK
        )

        # Definir cookies com HttpOnly, Secure, SameSite, e Path='/api'
        # Usamos o método set_cookie do Django
        secure = not self.request.is_secure()  # ou use DEBUG
        response.set_cookie(
            'vitaly_access',
            access_token,
            httponly=True,
            secure=secure,
            samesite='Lax',  # ou 'Strict'
            path='/api'      # path específico
        )
        response.set_cookie(
            'vitaly_refresh',
            refresh_token,
            httponly=True,
            secure=secure,
            samesite='Lax',
            path='/api'
        )

        # Também envia o fingerprint em um cookie não HttpOnly (para o frontend ler)
        response.set_cookie(
            'vitaly_fingerprint',
            raw_fingerprint,
            httponly=False,
            secure=secure,
            samesite='Lax',
            path='/'
        )

        # Log de login
        AccessAuditLog.objects.create(
            acting_user=user,
            action=AuditAction.VISUALIZACAO,
            resource_type='AUTH',
            resource_id=user.id,
            ip_address=request.META.get('REMOTE_ADDR')
        )

        return response