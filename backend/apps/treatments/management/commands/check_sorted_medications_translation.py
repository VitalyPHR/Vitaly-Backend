import json
from django.core.management.base import BaseCommand
import logging

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = "Verifica se o arquivo ddi_to_pt.json está ordenado alfabeticamente"
    
    def handle(self, *args, **options):
        with open('apps/treatments/data/ddi_to_pt.json', encoding='utf-8') as f:
            data = json.load(f)
            keys = list(data['mappings'].keys())
            sorted_keys = sorted(keys)
            
            if keys == sorted_keys:
                self.stdout.write(self.style.SUCCESS('✅ Todas as chaves estão em ordem alfabética!'))
            else:
                self.stdout.write(self.style.WARNING('❌ Chaves fora de ordem:'))
                for i, (k, sk) in enumerate(zip(keys, sorted_keys)):
                    if k != sk:
                        logger.error(f'  Posição {i}: encontrado \"{k}\", esperado \"{sk}\"')
                        break