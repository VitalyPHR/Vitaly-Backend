import hashlib
import logging
import datetime
from django.utils.crypto import get_random_string
from rest_framework import status
from rest_framework.response import Response
from rest_framework.permissions import AllowAny
from rest_framework.views import APIView
from allauth.socialaccount.providers.oauth2.client import OAuth2Client
from allauth.socialaccount.helpers import complete_social_login
from allauth.socialaccount.models import SocialAccount
from django.contrib.auth import get_user_model
from rest_framework_simplejwt.tokens import RefreshToken
from apps.users.models import UserDevice
from apps.users.models import ConsentRecord, ConsentType
from apps.sharing.models import AccessAuditLog, AuditAction
from common.services import log_audit_action
from apps.users.models import Profile, ProfileTypes, GenderBiologic


User = get_user_model()
logger = logging.getLogger(__name__)

class CustomSocialLoginView(APIView):
    """
    View para login social via OAuth2 (Google, Facebook, etc.)
    Recebe o token do frontend (via provider) e retorna JWT + fingerprint
    """
    permission_classes = [AllowAny]

    def post(self, request, *args, **kwargs):
        # 1. Extrai dados do request
        provider = request.data.get('provider')  # 'google', 'facebook', etc.
        access_token = request.data.get('access_token')
        id_token = request.data.get('id_token')  # usado pelo Google

        if not provider or not (access_token or id_token):
            return Response(
                {'detail': 'Provider e token são obrigatórios'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            # 2. Autentica via allauth
            from allauth.socialaccount.providers import registry
            from allauth.socialaccount.helpers import complete_social_login

            
            provider_class = registry.get_provider(provider)
            if not provider_class:
                return Response(
                    {'detail': f'Provider {provider} não suportado'},
                    status=status.HTTP_400_BAD_REQUEST
                )

            # Cria cliente OAuth2 (necessário para o allauth)
            client = OAuth2Client(request, provider_class)

            # Essa função do allauth faz o processo completo de autenticação social
            social_login = provider_class.oauth2_complete(request, access_token, id_token)

            if not social_login:
                return Response(
                    {'detail': 'Falha na autenticação social'},
                    status=status.HTTP_400_BAD_REQUEST
                )

            # Completa o login social (cria usuário se não existir)
            # Isso também chama os sinais do allauth
            social_login.user = social_login.account.user

            if not Profile.objects.filter(owner_user=social_login.user).exists():
                extra_data = social_login.account.extra_data
                first_name = extra_data.get('given_name', '') or extra_data.get('first_name', '')
                last_name = extra_data.get('family_name', '') or extra_data.get('last_name', '')
                full_name = f"{first_name} {last_name}".strip() or social_login.user.email.split('@')[0]
                gender_choice = GenderBiologic.MASCULINO if extra_data.get('gender') == 'male' else GenderBiologic.FEMININO
                birth_date = extra_data.get('birthday')
            if birth_date:
                try:
                    birth_date = datetime.datetime.strptime(birth_date, '%Y-%m-%d').date()
                except ValueError:
                    birth_date = datetime.date(2000, 1, 1)
            else:
                birth_date = datetime.date(2000, 1, 1)

            Profile.objects.create(
                owner_user=social_login.user,
                linked_user=None,
                profile_type=ProfileTypes.TITULAR,
                full_name=full_name,
                cpf=None,
                gender_biologic=gender_choice,
                date_of_birth=birth_date,
                view_mode_preference='PADRAO',
            )

            # 3. Gera fingerprint
            raw_fingerprint = get_random_string(64)
            fingerprint_hash = hashlib.sha256(raw_fingerprint.encode()).hexdigest()

            # 4. Cria ou atualiza dispositivo
            device, created = UserDevice.objects.get_or_create(
                user=social_login.user,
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

            # 5. Gera tokens JWT
            refresh = RefreshToken.for_user(social_login.user)

            # Adiciona fingerprint ao payload do access token
            access_token_jwt = refresh.access_token
            access_token_jwt['fingerprint_hash'] = fingerprint_hash

            # 6. Cria consentimentos se for novo usuário (ainda não tem)
            if not ConsentRecord.objects.filter(user=social_login.user).exists():
                ConsentRecord.objects.create(
                    user=social_login.user,
                    consent_type=ConsentType.TERMOS_DE_USO,
                    terms_version='1.0',
                    ip_address=request.META.get('REMOTE_ADDR')
                )
                ConsentRecord.objects.create(
                    user=social_login.user,
                    consent_type=ConsentType.DADOS_SENSIVEIS_SAUDE,
                    terms_version='1.0',
                    ip_address=request.META.get('REMOTE_ADDR')
                )

            # 7. Log de acesso
            log_audit_action(
                acting_user=social_login.user,
                action=AuditAction.LOGIN,
                resource_type='AUTH',
                resource_id=social_login.user.id,
                request=request
            )

            # 8. Construir resposta (similar ao CustomLoginView)
            response = Response(
                {
                    'user': {
                        'id': str(social_login.user.id),
                        'email': social_login.user.email,
                        'role': social_login.user.role,
                    }
                },
                status=status.HTTP_200_OK
            )

            secure = self.request.is_secure()
            response.set_cookie(
                'vitaly_access',
                str(access_token_jwt),
                httponly=True,
                secure=secure,
                samesite='Strict',
                path='/api'
            )
            response.set_cookie(
                'vitaly_refresh',
                str(refresh),
                httponly=True,
                secure=secure,
                samesite='Strict',
                path='/api'
            )
            response.set_cookie(
                'vitaly_fingerprint',
                raw_fingerprint,
                httponly=True,
                secure=secure,
                samesite='Strict',
                path='/'
            )

            return response

        except Exception as e:
            logger.error(f"Erro no login social: {e}")
            return Response(
                {'detail': f'Erro na autenticação social: {str(e)}'},
                status=status.HTTP_400_BAD_REQUEST
            )