import hashlib
import logging
from django.utils.crypto import get_random_string
from rest_framework import status
from rest_framework.response import Response
from rest_framework.permissions import AllowAny
from rest_framework.views import APIView
from allauth.socialaccount.providers import registry
from allauth.socialaccount.helpers import complete_social_login
from django.contrib.auth import get_user_model
from rest_framework_simplejwt.tokens import RefreshToken
from apps.users.models import UserDevice, ConsentRecord, ConsentType
from apps.sharing.models import AuditAction
from common.services import log_audit_action
import datetime

User = get_user_model()
logger = logging.getLogger(__name__)

class CustomSocialLoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request, *args, **kwargs):
        provider = request.data.get('provider')
        access_token = request.data.get('access_token')
        id_token = request.data.get('id_token')  # opcional

        if not provider or not (access_token or id_token):
            return Response(
                {'detail': 'Provider e token são obrigatórios'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            # 1. Obtém o provider usando o método correto
            provider_class = registry.get_provider(provider)  # <--- MÉTODO CORRETO
            if not provider_class:
                return Response(
                    {'detail': f'Provider {provider} não suportado'},
                    status=status.HTTP_400_BAD_REQUEST
                )

            # 2. Cria o SocialLogin a partir do token
            social_login = provider_class.sociallogin_from_response(
                request,
                {'access_token': access_token, 'id_token': id_token}
            )

            if not social_login:
                return Response(
                    {'detail': 'Falha na autenticação social'},
                    status=status.HTTP_400_BAD_REQUEST
                )

            # 3. Completa o login (cria/recupera usuário)
            # Isso também chama os sinais do allauth
            social_login.user = social_login.account.user

            # 4. Gera fingerprint
            raw_fingerprint = get_random_string(64)
            fingerprint_hash = hashlib.sha256(raw_fingerprint.encode()).hexdigest()

            # 5. Cria ou atualiza dispositivo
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

            # 6. Gera tokens JWT
            refresh = RefreshToken.for_user(social_login.user)
            access_token_jwt = refresh.access_token
            access_token_jwt['fingerprint_hash'] = fingerprint_hash

            # 7. Cria consentimentos (se novo usuário)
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

            # 8. Cria perfil (se não existir)
            from apps.users.models import Profile, ProfileTypes, GenderBiologic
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
                    except:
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

            # 9. Log de acesso
            log_audit_action(
                acting_user=social_login.user,
                action=AuditAction.LOGIN,
                resource_type='AUTH',
                resource_id=social_login.user.id,
                request=request
            )

            # 10. Resposta com cookies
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
            logger.error(f"Erro no login social: {e}", exc_info=True)
            return Response(
                {'detail': f'Erro na autenticação social: {str(e)}'},
                status=status.HTTP_400_BAD_REQUEST
            )