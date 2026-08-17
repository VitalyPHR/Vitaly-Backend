class FingerprintMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        # Ignora endpoints de auth
        if request.path.startswith('/api/auth/'):
            return self.get_response(request)
        # ... resto da lógica