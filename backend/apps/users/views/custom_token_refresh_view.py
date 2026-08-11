from rest_framework_simplejwt.views import TokenRefreshView
from rest_framework import status
from rest_framework.response import Response



class CustomTokenRefreshView(TokenRefreshView):
    def post(self, request, *args, **kwargs):
        # O refresh token está no cookie 'vitaly_refresh'
        refresh_token = request.COOKIES.get('vitaly_refresh')
        if not refresh_token:
            return Response({'detail': 'Refresh token não fornecido'}, status=status.HTTP_401_UNAUTHORIZED)

        # Criar um novo request com o refresh token no body (como o TokenRefreshView espera)
        request.data['refresh'] = refresh_token
        response = super().post(request, *args, **kwargs)

        if response.status_code == 200:
            # Atualizar o cookie do access token com o novo token
            new_access = response.data.get('access')
            if new_access:
                secure = not self.request.is_secure()
                response.set_cookie(
                    'vitaly_access',
                    new_access,
                    httponly=True,
                    secure=secure,
                    samesite='Lax',
                    path='/api'
                )
                # Remove o access do body para não enviar (opcional)
                response.data.pop('access', None)
                # Se houver novo refresh (rotação), atualizamos o cookie refresh
                new_refresh = response.data.get('refresh')
                if new_refresh:
                    response.set_cookie(
                        'vitaly_refresh',
                        new_refresh,
                        httponly=True,
                        secure=secure,
                        samesite='Lax',
                        path='/api'
                    )
                    response.data.pop('refresh', None)
        return response