import hashlib
import logging

from allauth.socialaccount.adapter import get_adapter
from allauth.socialaccount.models import SocialAccount, SocialApp, SocialToken
from allauth.socialaccount.providers.oauth2.client import OAuth2Error
from django.contrib.auth import get_user_model
from django.core.exceptions import MultipleObjectsReturned, ValidationError
from django.db import DatabaseError, IntegrityError, transaction
from django.utils.crypto import get_random_string
from drf_spectacular.utils import OpenApiResponse, extend_schema
from requests import RequestException
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from apps.sharing.models import AuditAction
from apps.users.models import UserDevice
from apps.users.selectors.user_selectors import get_account_profile
from apps.users.session_cookies import set_session_cookies
from apps.users.social_adapter import (
    GoogleUnavailable,
    VitalyGoogleOAuth2Adapter,
    validate_google_access_token,
)
from common.services import log_audit_action

User = get_user_model()
logger = logging.getLogger(__name__)


def social_error(code, detail, http_status):
    return Response({'code': code, 'detail': detail}, status=http_status)


class CustomSocialLoginView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(
        summary='Login com Google',
        request={
            'application/json': {
                'type': 'object',
                'required': ['provider'],
                'anyOf': [{'required': ['id_token']}, {'required': ['access_token']}],
                'properties': {
                    'provider': {'type': 'string', 'enum': ['google']},
                    'access_token': {'type': 'string'},
                    'id_token': {'type': 'string'},
                },
            },
        },
        responses={
            200: OpenApiResponse(
                description='Sessão iniciada. Os tokens são retornados em cookies HttpOnly.',
                response={
                    'type': 'object',
                    'properties': {
                        'user': {
                            'type': 'object',
                            'properties': {
                                'id': {'type': 'string', 'format': 'uuid'},
                                'email': {'type': 'string', 'format': 'email'},
                                'role': {'type': 'string'},
                            },
                        },
                        'profile_setup_required': {'type': 'boolean'},
                    },
                },
            ),
            400: OpenApiResponse(description='Parâmetros inválidos ou credencial rejeitada.'),
            403: OpenApiResponse(description='Conta indisponível para login.'),
            409: OpenApiResponse(description='Conflito com uma conta existente.'),
            500: OpenApiResponse(description='Falha ao iniciar a sessão.'),
            503: OpenApiResponse(description='Login com Google indisponível.'),
        },
    )
    def post(self, request, *args, **kwargs):
        provider = request.data.get('provider')
        access_token = request.data.get('access_token')
        id_token = request.data.get('id_token')

        if not provider or not (access_token or id_token):
            return social_error(
                'social_request_invalid', 'Provider e token são obrigatórios.', status.HTTP_400_BAD_REQUEST,
            )
        if provider != 'google':
            return social_error(
                'social_provider_unsupported', 'Provedor não suportado.', status.HTTP_400_BAD_REQUEST,
            )
        if not isinstance(id_token or access_token, str) or (access_token and not isinstance(access_token, str)):
            return social_error(
                'social_request_invalid', 'A credencial de login é inválida.', status.HTTP_400_BAD_REQUEST,
            )

        account_adapter = get_adapter(request)
        try:
            app = account_adapter.get_app(request, provider='google')
        except (SocialApp.DoesNotExist, MultipleObjectsReturned):
            logger.warning('Configuração do login com Google ausente ou ambígua')
            return social_error(
                'social_configuration', 'O login com Google está indisponível.', status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        if not app.client_id or not app.secret:
            logger.warning('Credenciais do login com Google incompletas')
            return social_error(
                'social_configuration', 'O login com Google está indisponível.', status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        token = SocialToken(app=app, token=access_token or '')
        try:
            login = VitalyGoogleOAuth2Adapter(request).complete_login(
                request, app, token, response={'id_token': id_token},
            )
            if not id_token:
                validate_google_access_token(account_adapter, access_token, app.client_id, login.account.uid)
        except (RequestException, GoogleUnavailable):
            logger.warning('Google indisponível durante a verificação da credencial')
            return social_error(
                'social_unavailable', 'O Google está temporariamente indisponível. Tente novamente.',
                status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        except (OAuth2Error, ValidationError, KeyError):
            return social_error(
                'social_token_invalid', 'Token inválido ou expirado. Tente entrar com Google novamente.',
                status.HTTP_400_BAD_REQUEST,
            )

        login.token = token
        login.state = {}
        try:
            return self.start_session(request, login, uses_id_token=bool(id_token))
        except DatabaseError as error:
            diagnostics = getattr(error.__cause__, 'diag', None)
            if isinstance(error, IntegrityError) and getattr(diagnostics, 'constraint_name', None) == 'unique_email_active':
                return social_error(
                    'social_account_conflict',
                    'Já existe uma conta com este e-mail. Entre pelo seu método de login habitual.',
                    status.HTTP_409_CONFLICT,
                )
            logger.error('Erro no banco ao iniciar sessão com Google (%s)', type(error).__name__)
            return social_error(
                'social_login_failed', 'Não foi possível iniciar a sessão. Tente novamente.',
                status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    @transaction.atomic
    def start_session(self, request, login, *, uses_id_token):
        login.lookup()
        current_provider = login.account.provider
        if current_provider in ('google', 'Google') and login.account.pk is None and not login.is_existing:
            # The previous Google app used this capitalized provider ID.
            login.account.provider = 'Google' if current_provider == 'google' else 'google'
            login.lookup()
            if login.account.pk is None:
                login.account.provider = current_provider

        if login.account.pk is None:
            claims = login.account.extra_data
            email = claims.get('email') or ''
            verified_claim = 'email_verified' if uses_id_token else 'verified_email'
            if claims.get(verified_claim) is True and email.lower().endswith('@gmail.com'):
                users = list(User.objects.select_for_update().filter(email__iexact=email)[:2])
                if len(users) > 1:
                    return social_error(
                        'social_account_conflict',
                        'Não foi possível vincular este e-mail. Entre pelo método habitual.',
                        status.HTTP_409_CONFLICT,
                    )
                if users:
                    login.user = users[0]
                    accounts = SocialAccount.objects.filter(user=login.user, provider__in=('google', 'Google'))
                    existing = accounts.filter(uid=login.account.uid).first()
                    if existing:
                        login.account = existing
                    elif accounts.exists():
                        return social_error(
                            'social_account_conflict', 'Esta conta já tem um login Google vinculado.',
                            status.HTTP_409_CONFLICT,
                        )

        user = login.user
        if not user.is_active or user.deleted_at is not None:
            return social_error(
                'social_account_unavailable', 'Esta conta não está disponível para login.',
                status.HTTP_403_FORBIDDEN,
            )
        if login.account.pk is None:
            login.save(request, connect=login.is_existing)

        fingerprint = get_random_string(64)
        fingerprint_hash = hashlib.sha256(fingerprint.encode()).hexdigest()
        UserDevice.objects.create(
            user=user,
            device_id=fingerprint,
            fingerprint_hash=fingerprint_hash,
            user_agent=request.META.get('HTTP_USER_AGENT', ''),
            ip_address=request.META.get('REMOTE_ADDR'),
            is_active=True,
        )
        refresh = RefreshToken.for_user(user)
        refresh['fingerprint_hash'] = fingerprint_hash
        access = refresh.access_token
        profile = get_account_profile(user)

        log_audit_action(
            acting_user=user, profile=profile, action=AuditAction.LOGIN,
            resource_type='AUTH', resource_id=user.id, request=request,
        )

        response = Response({
            'user': {'id': str(user.id), 'email': user.email, 'role': user.role},
            'profile_setup_required': profile is None,
        })
        set_session_cookies(
            response, request, access_token=str(access), refresh_token=str(refresh), fingerprint=fingerprint,
        )
        return response
