# apps/users/views/custom_token_refresh_view.py
import hashlib
import hmac
import logging
from rest_framework_simplejwt.views import TokenRefreshView
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from rest_framework import status
from rest_framework.response import Response
from django.contrib.auth import get_user_model
from apps.users.models import UserDevice
from rest_framework_simplejwt.tokens import RefreshToken, AccessToken

logger = logging.getLogger(__name__)
User = get_user_model()

class CustomTokenRefreshView(TokenRefreshView):
    def post(self, request, *args, **kwargs):
        # 1. Obter refresh token do cookie
        refresh_token = request.COOKIES.get('vitaly_refresh')
        if not refresh_token:
            return Response(
                {'detail': 'Refresh token não fornecido'},
                status=status.HTTP_401_UNAUTHORIZED
            )

        # 2. Validar fingerprint
        raw_fingerprint = request.COOKIES.get('vitaly_fingerprint')
        if not raw_fingerprint:
            return Response(
                {'detail': 'Fingerprint não fornecido'},
                status=status.HTTP_401_UNAUTHORIZED
            )
        fingerprint_hash = hashlib.sha256(raw_fingerprint.encode()).hexdigest()

        # 3. Validar assinatura/expiração do refresh e localizar o usuário
        try:
            token_obj = RefreshToken(refresh_token)
            user_id = token_obj.get('user_id')
            user = User.objects.get(id=user_id)
        except (TokenError, User.DoesNotExist, ValueError, TypeError):
            logger.warning("Refresh token inválido ou usuário indisponível")
            return Response(
                {'detail': 'Token inválido ou usuário não encontrado'},
                status=status.HTTP_401_UNAUTHORIZED
            )

        if not user.is_active or user.deleted_at is not None:
            return Response({'detail': 'Conta indisponível.'}, status=status.HTTP_401_UNAUTHORIZED)

        # Um refresh de uma sessão não pode usar o fingerprint de outra sessão.
        expected_hash = token_obj.get('fingerprint_hash')
        if (not isinstance(expected_hash, str) or not expected_hash.isascii()
                or not hmac.compare_digest(expected_hash, fingerprint_hash)):
            return Response({'detail': 'Fingerprint incompatível com a sessão.'},
                            status=status.HTTP_401_UNAUTHORIZED)

        # 4. Verificar dispositivo associado ao fingerprint
        device_exists = UserDevice.objects.filter(
            user=user,
            fingerprint_hash=fingerprint_hash,
            is_active=True
        ).exists()
        if not device_exists:
            logger.warning("Dispositivo indisponível para renovação da sessão")
            return Response(
                {'detail': 'Dispositivo não autorizado para esta sessão'},
                status=status.HTTP_401_UNAUTHORIZED
            )

        # 5. Usar serializer padrão para validar refresh e obter novos tokens (com rotação)
        serializer = self.get_serializer(data={'refresh': refresh_token})
        try:
            serializer.is_valid(raise_exception=True)
        except TokenError as e:
            raise InvalidToken(e.args[0])

        validated_data = serializer.validated_data
        access_token_str = validated_data.get('access')
        refresh_token_new = validated_data.get('refresh')  # se rotacionar

        # 6. Injetar fingerprint no access token gerado (CORREÇÃO AQUI)
        if access_token_str:
            # Cria um objeto AccessToken a partir da string
            access_token_obj = AccessToken(access_token_str)
            # Adiciona o claim fingerprint_hash
            access_token_obj['fingerprint_hash'] = fingerprint_hash
            # Serializa de volta para string
            access_token_str = str(access_token_obj)

        # 7. Construir resposta (sem dados no corpo)
        response = Response(status=status.HTTP_200_OK)
        secure = request.is_secure()

        if access_token_str:
            response.set_cookie(
                'vitaly_access',
                access_token_str,
                httponly=True,
                secure=secure,
                samesite='Strict',
                path='/api'
            )

        if refresh_token_new:
            response.set_cookie(
                'vitaly_refresh',
                refresh_token_new,
                httponly=True,
                secure=secure,
                samesite='Strict',
                path='/api'
            )

        # Cookie fingerprint permanece o mesmo
        return response
