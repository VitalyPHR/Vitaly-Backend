from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase

from apps.records.models import Allergen, AllergenMembership


class EnrichAllergensTest(TestCase):
    @patch('apps.treatments.management.commands.enrich_allergens.sleep')
    @patch('apps.treatments.management.commands.enrich_allergens.ingredient_classes')
    def test_atc_enrichment_preserves_clinical_membership(self, ingredient_classes, _sleep):
        substance = Allergen.objects.create(name='Amoxicilina', kind=Allergen.Kind.SUBSTANCE)
        group = Allergen.objects.create(name='Penicillins (J01CA)', kind=Allergen.Kind.CLASS)
        edge = AllergenMembership.objects.create(
            group=group, substance=substance, source='CLINICAL: fonte revisada'
        )
        ingredient_classes.return_value = ('C0002645', '723', {'J01CA': 'Penicillins'})

        call_command('enrich_allergens', substance='Amoxicilina', term='amoxicillin')

        edge.refresh_from_db()
        self.assertEqual(edge.source, 'CLINICAL: fonte revisada')
        substance.refresh_from_db()
        self.assertEqual(substance.umls_cui, 'C0002645')
