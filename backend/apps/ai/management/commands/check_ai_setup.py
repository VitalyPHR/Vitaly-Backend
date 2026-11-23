import json
from urllib.error import URLError
from urllib.request import Request, urlopen
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = 'Confere o serviço interno e indica chaves faltantes sem chamar providers.'

    def handle(self, *args, **options):
        if len(settings.AI_INTERNAL_TOKEN) < 32:
            raise CommandError('Configure AI_INTERNAL_TOKEN com pelo menos 32 caracteres.')
        request = Request(settings.AI_SERVICE_URL.rstrip('/') + '/api/v1/ai/health',
                          headers={'Authorization': 'Bearer ' + settings.AI_INTERNAL_TOKEN})
        try:
            with urlopen(request, timeout=5) as response:
                result = json.loads(response.read(16000))
            if not isinstance(result, dict) or result.get('status') != 'healthy':
                raise ValueError()
            mode = result['mode']
            routes = result['routes']
            if mode not in {'mock', 'live'} or not isinstance(routes, list):
                raise ValueError()
            for route in routes:
                if (not isinstance(route, dict) or not isinstance(route.get('key_configured'), bool)
                        or not isinstance(route.get('provider'), str) or not isinstance(route.get('model'), str)):
                    raise ValueError()
        except (URLError, OSError, ValueError, KeyError, TypeError):
            raise CommandError('Serviço de IA indisponível ou contrato de health inválido.') from None
        self.stdout.write(self.style.SUCCESS(f'Serviço interno e Redis: OK. Modo: {mode}.'))
        for route in routes:
            state = 'configurada' if route['key_configured'] else 'faltante'
            self.stdout.write(f"{route['provider']} / {route['model']}: chave {state}.")
        if not routes:
            self.stdout.write('Configure AI_ROUTES antes de ativar live.')
        if not any(route['key_configured'] for route in routes):
            self.stdout.write('Próxima etapa: inserir as chaves de API no .env local.')
        self.stdout.write('Nenhum provider foi chamado; chaves e disponibilidade de modelos não foram validadas.')
