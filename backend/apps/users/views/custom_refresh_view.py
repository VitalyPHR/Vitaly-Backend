from dj_rest_auth.views import PasswordChangeView

class CustomRefreshView(PasswordChangeView):  # não é refresh, mas podemos criar um view específica
    # Como o refresh token é feito via /api/auth/token/refresh/, precisamos substituir essa view também.
    # Vamos criar uma view que lê o refresh token do cookie e retorna novo access token.
    pass