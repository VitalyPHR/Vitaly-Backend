# backend/core/middleware.py

class FingerprintMiddleware:
    """
    Middleware "guarda-chuva" para rotas relacionadas a fingerprint de dispositivo.

    A validação de fato do fingerprint (comparação do cookie com o hash
    embutido no JWT) já é feita pela permissão DRF `FingerprintPermission`
    (apps/users/permissions.py), aplicada apenas às views da API via
    DEFAULT_PERMISSION_CLASSES.

    Este middleware existe para requisições que não passam pelo DRF
    (ex: /admin, /static) e simplesmente repassa a resposta adiante,
    sem interferir. Se no futuro for necessário adicionar lógica extra
    aqui (ex: logging, headers customizados), adicione DENTRO do método
    __call__, mas SEMPRE mantenha um único `return response` no final,
    fora de qualquer `if`.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        # Endpoints de autenticação não precisam de nenhum processamento extra
        if request.path.startswith('/api/auth/'):
            return self.get_response(request)

        # Qualquer outra rota (/admin, /api/*, /static, etc.)
        response = self.get_response(request)

        # Se precisar adicionar lógica pós-processamento no futuro, faça aqui,
        # ANTES do return — nunca dentro de um if que possa não ser executado.

        return response