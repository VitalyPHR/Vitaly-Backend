import os
from time import sleep

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.records.models import Allergen, AllergenMembership
from apps.records.services.allergen_terminology import ingredient_classes, TerminologyUnavailable


class Command(BaseCommand):
    help = "Enriquece princípios ativos do catálogo com conceitos UMLS/RxNorm e classes ATC do RxClass."

    def add_arguments(self, parser):
        parser.add_argument('--substance', help='Nome exato do ingrediente local.')
        parser.add_argument('--term', help='Nome equivalente em inglês, conferido pelo operador.')

    def handle(self, *args, **options):
        substances = Allergen.objects.filter(kind='SUBSTANCE').order_by('name')
        if options['term'] and not options['substance']:
            raise CommandError('--term requer --substance.')
        if options['substance']:
            substances = substances.filter(name__iexact=options['substance'])
        if not substances.exists():
            raise CommandError('Nenhum ingrediente encontrado. Execute sync_allergens e confira o nome.')
        key = os.getenv('UMLS_API_KEY')
        if not key:
            self.stdout.write('UMLS_API_KEY ausente. Usando a API pública RxNorm/RxClass.')
        identified = enriched = via_uts = 0
        for substance in substances.iterator():
            try:
                result = ingredient_classes(options['term'] or substance.name, key)
            except (TerminologyUnavailable, KeyError, TypeError, ValueError) as exc:
                raise CommandError('Serviço NLM indisponível ou resposta inválida. Execute novamente.') from None
            sleep(0.25)
            if result is None:
                continue
            cui, rx, groups = result
            with transaction.atomic():
                if cui:
                    substance.umls_cui = cui
                    substance.save(update_fields=['umls_cui'])
                    via_uts += 1
                source = f'RxClass ATC (RxCUI {rx})'
                keep = []
                for code, name in groups.items():
                    label = f'{name} ({code})'
                    group, _ = Allergen.objects.get_or_create(kind='CLASS', name=label)
                    edge, created = AllergenMembership.objects.get_or_create(
                        group=group, substance=substance, defaults={'source': source})
                    if not created and edge.source.startswith('RxClass ATC (') and edge.source != source:
                        edge.source = source
                        edge.save(update_fields=['source'])
                    keep.append(edge.pk)
                AllergenMembership.objects.filter(substance=substance, source__startswith='RxClass ATC (').exclude(pk__in=keep).delete()
            identified += 1
            enriched += len(groups)
        self.stdout.write(f'Ingredientes identificados: {identified}; identificados via UTS: {via_uts}; vínculos ATC: {enriched}.')
