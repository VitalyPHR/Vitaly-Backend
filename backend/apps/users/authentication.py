import logging
from django.conf import settings
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError

logger = logging.getLogger(__name__)


class CookieJWTAuthentication(JWTAuthentication):
    """
    Autenticação JWT que lê o token do cookie 'vitaly_access' quando
    o cabeçalho Authorization não está presente.
    """

    def authenticate(self, request):
        # ── Log de entrada (só em rotas sensíveis, pra não poluir) ──
        debug = request.path.startswith('/api/auth/user') or request.path.startswith('/api/auth/login')
        if debug:
            logger.warning(
                f"[Auth] path={request.path} "
                f"cookies={list(request.COOKIES.keys())} "
                f"tem_header_auth={self.get_header(request) is not None}"
            )

        # 1. Cabeçalho Authorization primeiro (Swagger/Postman)
        header = self.get_header(request)
        if header is not None:
            raw_token = self.get_raw_token(header)
            if raw_token is not None:
                try:
                    validated_token = self.get_validated_token(raw_token)
                    if debug:
                        logger.warning("[Auth] Autenticado via header Authorization")
                    return self.get_user(validated_token), validated_token
                except InvalidToken as e:
                    if debug:
                        logger.warning(f"[Auth] Header Authorization inválido: {e}")
                    # cai pro cookie

        # 2. Cookie vitaly_access
        raw_token = request.COOKIES.get('vitaly_access')
        if raw_token is None:
            if debug:
                logger.warning(
                    "[Auth] Nenhum cookie 'vitaly_access' na request. "
                    f"Cookies disponíveis: {list(request.COOKIES.keys())}"
                )
            return None

        if debug:
            logger.warning(
                f"[Auth] Cookie 'vitaly_access' encontrado. "
                f"Prefixo={raw_token[:20]}... Tamanho={len(raw_token)}"
            )

        try:
            validated_token = self.get_validated_token(raw_token)
        except (InvalidToken, TokenError) as e:
            logger.warning(f"[Auth] Cookie vitaly_access inválido: {type(e).__name__}: {e}")
            raise

        user = self.get_user(validated_token)
        if debug:
            logger.warning(f"[Auth] Autenticado via cookie como {user.email}")
        return user, validated_token