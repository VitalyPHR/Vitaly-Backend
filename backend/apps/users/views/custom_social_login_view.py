import datetime
import hashlib
import logging

from django.contrib.auth import get_user_model
from django.core.exceptions import ObjectDoesNotExist, MultipleObjectsReturned
from django.utils.crypto import get_random_string
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from allauth.socialaccount.adapter import get_adapter
from allauth.socialaccount.models import SocialToken
from allauth.socialaccount.providers.google.views import GoogleOAuth2Adapter

from drf_spectacular.utils import extend_schema, OpenApiResponse, OpenApiExample

from apps.sharing.models import AuditAction
from apps.users.models import ConsentRecord, ConsentType, UserDevice
from common.services import log_audit_action

User = get_user_model()
logger = logging.getLogger(__name__)

# ============================================================
# Mapeamento provider -> adapter do allauth
# Adicione aqui novos providers conforme forem habilitados
# ============================================================
ADAPTER_MAP = {
    'google': GoogleOAuth2Adapter,
    
}
""" facebook: FacebookOAuth2Adapter,
    apple: AppleOAuth2Adapter, Depois adicionar isso quando for fazendo """

class CustomSocialLoginView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(
        summary="Login social via OAuth2 (Google, Facebook, etc.)",
        description="""
        Realiza autenticação usando tokens OAuth2 de provedores externos.
        
        **Como obter o token:**
        - Google: Use o OAuth Playground ou SDK do frontend para obter o access_token.
        - Facebook: Use o SDK do Facebook para obter o access_token.
        
        **Observações:**
        - O endpoint aceita tanto `access_token` quanto `id_token` (Google).
        - Se o usuário não existir, será criado automaticamente.
        - Consentiementos LGPD e perfil serão criados para novos usuários.
        - Os tokens JWT serão retornados como cookies HttpOnly.
        """,
        request={
            'application/json': {
                'type': 'object',
                'properties': {
                    'provider': {
                        'type': 'string',
                        'enum': ['google', 'facebook'],
                        'example': 'google',
                        'description': 'Provedor OAuth2 (google, facebook, etc.)'
                    },
                    'access_token': {
                        'type': 'string',
                        'example': 'ya29.a0Ad...',
                        'description': 'Access Token obtido do provedor (obrigatório)'
                    },
                    'id_token': {
                        'type': 'string',
                        'nullable': True,
                        'example': 'eyJhbGciOiJSUzI1NiIs...',
                        'description': 'ID Token (opcional, usado principalmente pelo Google)'
                    },
                },
                'required': ['provider', 'access_token']
            }
        },
        responses={
            200: OpenApiResponse(
                description='Login social bem-sucedido. Os tokens JWT são retornados como cookies HttpOnly.',
                response={
                    'type': 'object',
                    'properties': {
                        'user': {
                            'type': 'object',
                            'properties': {
                                'id': {'type': 'string', 'format': 'uuid', 'example': '550e8400-e29b-41d4-a716-446655440000'},
                                'email': {'type': 'string', 'example': 'usuario@gmail.com'},
                                'role': {'type': 'string', 'example': 'USUARIO_PRINCIPAL'},
                            }
                        }
                    }
                }
            ),
            400: OpenApiResponse(
                description='Erro na autenticação social (token inválido, provider não suportado, etc.)',
                response={
                    'type': 'object',
                    'properties': {
                        'detail': {'type': 'string', 'example': 'Provider google não suportado ou não configurado.'}
                    }
                }
            ),
        },
        examples=[
            OpenApiExample(
                'Exemplo de requisição Google',
                value={
                    'provider': 'google',
                    'access_token': 'ya29.a0Ad...'
                },
                request_only=True,
            ),
            OpenApiExample(
                'Exemplo de requisição Google com id_token',
                value={
                    'provider': 'google',
                    'access_token': 'ya29.a0Ad...',
                    'id_token': 'eyJhbGciOiJSUzI1NiIs...'
                },
                request_only=True,
            ),
        ]
    )
    def post(self, request, *args, **kwargs):
        provider = request.data.get('provider')
        access_token = request.data.get('access_token')
        id_token = request.data.get('id_token')  # opcional (Google costuma enviar)

        if not provider or not (access_token or id_token):
            return Response(
                {'detail': 'Provider e token são obrigatórios'},
                status=status.HTTP_400_BAD_REQUEST
            )

        adapter_class = ADAPTER_MAP.get(provider)
        if not adapter_class:
            return Response(
                {'detail': f'Provider {provider} não suportado ou não configurado.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            # ============================================================
            # 1. Instancia o adapter e obtém o SocialApp configurado
            # ============================================================
            adapter = adapter_class(request)

            try:
                # allauth resolves both environment settings and site-bound apps.
                social_app = get_adapter(request).get_app(request, provider=provider)
            except (ObjectDoesNotExist, MultipleObjectsReturned):
                return Response(
                    {'detail': f'Provider {provider} nao configurado ou configuracao duplicada.'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            if not social_app.client_id or not social_app.secret:
                return Response(
                    {'detail': f'Credenciais do provider {provider} incompletas.'},
                    status=status.HTTP_400_BAD_REQUEST
                )

            # ============================================================
            # 2. Monta o token e completa o login via adapter
            #    (é o adapter que valida o token junto ao provider e
            #    recupera os dados de perfil do usuário)
            # ============================================================
            social_token = SocialToken(app=social_app, token=access_token or '', token_secret='')

            # Para Google, se vier id_token, o adapter valida via JWKS;
            # caso contrário, ele busca o userinfo usando o access_token.
            extra_response_data = {'id_token': id_token} if id_token else {}

            try:
                social_login = adapter.complete_login(
                    request, social_app, social_token, response=extra_response_data
                )
            except Exception:
                logger.warning("Falha ao validar token com o provider %s", provider)
                return Response(
                    {'detail': 'Falha na autenticação social (Token inválido ou expirado)'},
                    status=status.HTTP_400_BAD_REQUEST
                )

            social_login.token = social_token
            social_login.state = {}

            # ============================================================
            # 3. Completa o login (cria/recupera usuário)
            # ============================================================
            social_login.lookup()
            authenticated_user = social_login.user
            # A valid provider token does not reactivate a disabled local account.
            if not authenticated_user.is_active or authenticated_user.deleted_at is not None:
                return Response(
                    {'detail': 'Conta indisponivel para autenticacao.'},
                    status=status.HTTP_403_FORBIDDEN
                )
            if social_login.account.pk is None:
                social_login.save(request, connect=authenticated_user.pk is not None)

            # ============================================================
            # 4. Gera fingerprint
            # ============================================================
            raw_fingerprint = get_random_string(64)
            fingerprint_hash = hashlib.sha256(raw_fingerprint.encode()).hexdigest()

            # ============================================================
            # 5. Cria ou atualiza dispositivo
            # ============================================================
            device, created = UserDevice.objects.get_or_create(
                user=authenticated_user,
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

            # ============================================================
            # 6. Gera tokens JWT
            # ============================================================
            refresh = RefreshToken.for_user(authenticated_user)
            refresh['fingerprint_hash'] = fingerprint_hash
            access_token_jwt = refresh.access_token
            access_token_jwt['fingerprint_hash'] = fingerprint_hash

            # ============================================================
            # 7. Cria consentimentos (se novo usuário)
            # ============================================================
            if not ConsentRecord.objects.filter(user=authenticated_user).exists():
                ConsentRecord.objects.create(
                    user=authenticated_user,
                    consent_type=ConsentType.TERMOS_DE_USO,
                    terms_version='1.0',
                    ip_address=request.META.get('REMOTE_ADDR')
                )
                ConsentRecord.objects.create(
                    user=authenticated_user,
                    consent_type=ConsentType.DADOS_SENSIVEIS_SAUDE,
                    terms_version='1.0',
                    ip_address=request.META.get('REMOTE_ADDR')
                )

            # ============================================================
            # 8. Cria perfil (se não existir)
            # ============================================================
            from apps.users.models import GenderBiologic, Profile, ProfileTypes
            if not Profile.objects.filter(owner_user=authenticated_user).exists():
                extra_data = social_login.account.extra_data
                first_name = extra_data.get('given_name', '') or extra_data.get('first_name', '')
                last_name = extra_data.get('family_name', '') or extra_data.get('last_name', '')
                full_name = f"{first_name} {last_name}".strip() or authenticated_user.email.split('@')[0]
                gender_choice = {
                    'male': GenderBiologic.MASCULINO,
                    'female': GenderBiologic.FEMININO,
                }.get(extra_data.get('gender'))
                birth_date = None
                try:
                    birth_date = datetime.date.fromisoformat(extra_data.get('birthday', ''))
                except (ValueError, TypeError):
                    pass

                # Google often omits these fields; collect them during onboarding.
                if gender_choice is not None and birth_date is not None:
                    Profile.objects.create(
                        owner_user=authenticated_user,
                        linked_user=None,
                        profile_type=ProfileTypes.TITULAR,
                        full_name=full_name,
                        cpf=None,
                        gender_biologic=gender_choice,
                        date_of_birth=birth_date,
                        view_mode_preference='PADRAO',
                    )

            # ============================================================
            # 9. Log de acesso
            # ============================================================
            log_audit_action(
                acting_user=authenticated_user,
                profile=authenticated_user.profile if hasattr(authenticated_user, 'profile') else None,
                action=AuditAction.LOGIN,
                resource_type='AUTH',
                resource_id=authenticated_user.id,
                request=request
            )

            # ============================================================
            # 10. Resposta com cookies
            # ============================================================
            response = Response(
                {
                    'user': {
                        'id': str(authenticated_user.id),
                        'email': authenticated_user.email,
                        'role': getattr(authenticated_user, 'role', None),
                        'profile_setup_required': not Profile.objects.filter(owner_user=authenticated_user).exists(),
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

        except Exception:
            logger.error("Erro no login social")
            return Response(
                {'detail': 'Erro interno na autenticação social.'},
                status=status.HTTP_400_BAD_REQUEST
            )