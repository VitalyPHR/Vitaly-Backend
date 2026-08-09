from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import InvalidToken

class CookieJWTAuthentication(JWTAuthentication):
    """
    Autenticação JWT que lê o token do cookie 'vitaly_access' quando
    o cabeçalho Authorization não está presente.
    """
    def authenticate(self, request):
        # 1. Tenta cabeçalho Authorization primeiro (útil para Swagger, Postman manual, etc.)
        header = self.get_header(request)
        if header is not None:
            raw_token = self.get_raw_token(header)
            if raw_token is not None:
                try:
                    validated_token = self.get_validated_token(raw_token)
                    return self.get_user(validated_token), validated_token
                except InvalidToken:
                    pass  # ignora e tenta o cookie

        # 2. Se não encontrou cabeçalho, procura no cookie vitaly_access
        raw_token = request.COOKIES.get('vitaly_access')
        if raw_token is not None:
            validated_token = self.get_validated_token(raw_token)
            return self.get_user(validated_token), validated_token

        # 3. Nenhum token encontrado
        return None