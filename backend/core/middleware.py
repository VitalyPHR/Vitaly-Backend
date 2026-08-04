import hashlib
import logging
from django.http import JsonResponse
from django.utils.deprecation import MiddlewareMixin
from rest_framework_simplejwt.tokens import AccessToken
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError

logger = logging.getLogger(__name__)

class FingerprintMiddleware(MiddlewareMixin):
    """
    Middleware que verifica se o fingerprint do dispositivo coincide com o hash
    armazenado no access token JWT.
    Aplica-se apenas a requisições autenticadas (exceto endpoints de autenticação).
    """
    def process_request(self, request):
        # Ignorar endpoints de autenticação e admin
        if request.path.startswith('/api/auth/') or request.path.startswith('/admin/'):
            return None

        # Verificar se há cookie de fingerprint
        raw_fingerprint = request.COOKIES.get('vitaly_fingerprint')
        if not raw_fingerprint:
            # Pode ser que o usuário não tenha realizado login ainda
            return None

        # Obter access token do cookie (HttpOnly) - não podemos acessar diretamente, mas o DRF já autenticou?
        # Como o token está em cookie, o DRF não o usa por padrão (usa header Authorization).
        # Precisamos configurar o JWTAuthentication para ler do cookie também.
        # Vamos modificar a autenticação para ler do cookie, mas é mais fácil usar o header.
        # Para simplificar, vamos assumir que o token está no header Authorization.
        # Ou podemos ler do cookie manualmente (mas HttpOnly impede).
        # Como o middleware é executado antes da autenticação do DRF, precisamos extrair o token do cookie.
        # Para isso, usamos request.COOKIES.get('vitaly_access')
        # Mas como é HttpOnly, o Django não o disponibiliza? Na verdade, HttpOnly impede acesso via JS, mas o servidor recebe todos os cookies normalmente.
        # Portanto, podemos ler:
        access_token_str = request.COOKIES.get('vitaly_access')
        if not access_token_str:
            return None  # Não há token, provavelmente não autenticado

        try:
            # Decodificar o token para obter o payload
            token = AccessToken(access_token_str)
            payload = token.payload
            fingerprint_hash_from_token = payload.get('fingerprint_hash')
            if not fingerprint_hash_from_token:
                # Se o token não tem fingerprint, ignoramos (ou pode bloquear)
                return None

            # Recalcular hash do fingerprint recebido
            computed_hash = hashlib.sha256(raw_fingerprint.encode()).hexdigest()
            if computed_hash != fingerprint_hash_from_token:
                # Fingerprint inválido
                logger.warning(f"Fingerprint mismatch para token {access_token_str[:10]}...")
                return JsonResponse({'detail': 'Fingerprint inválido'}, status=401)
            # Se bater, prossegue
        except (InvalidToken, TokenError, KeyError) as e:
            logger.error(f"Erro ao validar fingerprint: {e}")
            # Se token inválido, pode retornar 401 ou deixar o DRF tratar depois
            # Retornar 401 para evitar processamento desnecessário
            return JsonResponse({'detail': 'Token inválido'}, status=401)
        return None