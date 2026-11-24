from django.core.management.base import BaseCommand
from django.db import transaction

from apps.records.models import Allergen, MedicationIngredient
from apps.treatments.models import MedicationsCatalog, normalize_principle


class Command(BaseCommand):
    help = 'Sincroniza os alérgenos com os princípios ativos da coluna SUBSTÂNCIA do catálogo CMED.'

    @transaction.atomic
    def handle(self, *args, **options):
        source = 'ANVISA/CMED · coluna SUBSTÂNCIA'
        names = {}
        medications = []
        skipped = 0
        rows = MedicationsCatalog.objects.exclude(anvisa_registration__isnull=True).exclude(
            anvisa_registration=''
        ).values_list('id', 'active_principle')
        for med_id, text in rows.iterator():
            # A planilha separa ingredientes por ';'. Uma célula no limite do campo
            # pode ter sido truncada durante a importação e precisa ser revisada.
            parts = [' '.join(part.split()) for part in text.split(';')]
            if len(text) >= 255 or not all(parts) or any(part in ('-', 'N/A') for part in parts):
                skipped += 1
                continue
            keys = set()
            for part in parts:
                key = normalize_principle(part)
                if key:
                    names.setdefault(key, part)
                    keys.add(key)
            medications.append((med_id, keys))

        kind = Allergen.Kind.SUBSTANCE
        Allergen.objects.bulk_create(
            [Allergen(kind=kind, search_key=key, name=name) for key, name in names.items()],
            ignore_conflicts=True, batch_size=500,
        )
        catalog = dict(Allergen.objects.filter(kind=kind).values_list('search_key', 'id'))
        # Replace only this import's links. Existing Allergy rows keep their
        # stable concept IDs. Readers see the previous or the new generation.
        MedicationIngredient.objects.filter(source=source).delete()
        links = [MedicationIngredient(medication_id=med_id, substance_id=catalog[key], source=source)
                 for med_id, keys in medications for key in keys]
        MedicationIngredient.objects.bulk_create(links, batch_size=500, ignore_conflicts=True)
        self.stdout.write(f'{len(names)} substâncias; {len(links)} vínculos identificados; {skipped} entradas sem avaliação.')
