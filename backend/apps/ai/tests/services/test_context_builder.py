from apps.ai.tests.base import BaseAiTestCase
from apps.records.models import Allergy
from apps.ai.services.context_builder import build_context
import json


class ContextBuilderTests(BaseAiTestCase):
    def test_deleted_allergy_not_sent_and_no_identifiers(self):
        Allergy.objects.create(profile=self.profile, allergen_name='Alergênio fictício', severity='LEVE')
        removed = Allergy.objects.create(profile=self.profile, allergen_name='Excluído')
        removed.delete()
        context = build_context(self.profile)
        self.assertEqual(len(context['allergies']), 1)
        self.assertEqual(context['allergies'][0]['allergen_name'], 'Alergênio fictício')
        self.assertNotIn(self.profile.full_name, json.dumps(context))

    def test_large_context_is_bounded_and_marked(self):
        Allergy.objects.create(profile=self.profile, allergen_name='Fictício', reaction_notes='a' * 20000)
        context = build_context(self.profile)
        self.assertLessEqual(len(json.dumps(context)), 15000)
        self.assertTrue(context['truncated'])
