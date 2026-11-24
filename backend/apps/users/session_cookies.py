SESSION_COOKIE_PATHS = {
    'vitaly_access': '/api',
    'vitaly_refresh': '/api',
    'vitaly_fingerprint': '/',
}

SESSION_COOKIE_SAMESITE = 'Lax'


def set_session_cookies(response, request, *, access_token=None, refresh_token=None, fingerprint=None):
    values = {
        'vitaly_access': access_token,
        'vitaly_refresh': refresh_token,
        'vitaly_fingerprint': fingerprint,
    }
    for name, value in values.items():
        if value is not None:
            response.set_cookie(
                name,
                value,
                httponly=True,
                secure=request.is_secure(),
                samesite=SESSION_COOKIE_SAMESITE,
                path=SESSION_COOKIE_PATHS[name],
            )


def clear_session_cookies(response, request):
    for name, path in SESSION_COOKIE_PATHS.items():
        response.set_cookie(
            name,
            '',
            max_age=0,
            httponly=True,
            secure=request.is_secure(),
            samesite=SESSION_COOKIE_SAMESITE,
            path=path,
        )
