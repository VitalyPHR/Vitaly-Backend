from rest_framework_simplejwt.authentication import JWTAuthentication

class CookieJWTAuthentication(JWTAuthentication):
    def get_raw_token(self, request):
        header = super().get_raw_token(request)
        if header:
            return header
        access_token = request.COOKIES.get('vitaly_access')
        if not access_token:
            return None
        return access_token