from apps.ai.tests.base import BaseAiTestCase
from apps.records.models import Allergy
from apps.treatments.models import Treatment
from django.utils import timezone
from apps.ai.services.context_builder import build_context
import json


class ContextBuilderTests(BaseAiTestCase):
    def test_more_than_thirty_allergies_marks_context_incomplete(self):
        Allergy.objects.bulk_create([
            Allergy(profile=self.profile, allergen_name=f'Alergênio fictício {number}')
            for number in range(31)
        ])
        context = build_context(self.profile)
        self.assertEqual(len(context['allergies']), 30)
        self.assertTrue(context.get('truncated', False))

    def test_more_than_thirty_active_medications_marks_context_incomplete(self):
        Treatment.objects.bulk_create([
            Treatment(profile=self.profile, custom_medication_name=f'Medicamento fictício {number}',
                      dosage_instruction='Instrução fictícia', start_datetime=timezone.now())
            for number in range(31)
        ])
        context = build_context(self.profile)
        self.assertEqual(len(context['medications']), 30)
        self.assertTrue(context.get('truncated', False))

    def test_thirty_items_in_each_section_are_complete(self):
        Allergy.objects.bulk_create([
            Allergy(profile=self.profile, allergen_name=f'Alergênio fictício {number}')
            for number in range(30)
        ])
        Treatment.objects.bulk_create([
            Treatment(profile=self.profile, custom_medication_name=f'Medicamento fictício {number}',
                      dosage_instruction='Instrução fictícia', start_datetime=timezone.now())
            for number in range(30)
        ])
        context = build_context(self.profile)
        self.assertEqual(len(context['allergies']), 30)
        self.assertEqual(len(context['medications']), 30)
        self.assertFalse(context.get('truncated', False))

    def test_both_sections_can_be_incomplete(self):
        Allergy.objects.bulk_create([
            Allergy(profile=self.profile, allergen_name=f'Alergênio fictício {number}')
            for number in range(31)
        ])
        Treatment.objects.bulk_create([
            Treatment(profile=self.profile, custom_medication_name=f'Medicamento fictício {number}',
                      dosage_instruction='Instrução fictícia', start_datetime=timezone.now())
            for number in range(31)
        ])
        context = build_context(self.profile)
        self.assertEqual(len(context['allergies']), 30)
        self.assertEqual(len(context['medications']), 30)
        self.assertTrue(context['truncated'])

    def test_deleted_and_inactive_items_do_not_mark_context_incomplete(self):
        Allergy.objects.bulk_create([
            Allergy(profile=self.profile, allergen_name=f'Alergênio fictício {number}')
            for number in range(30)
        ])
        Allergy.objects.create(profile=self.profile, allergen_name='Excluído fictício',
                               deleted_at=timezone.now())
        Treatment.objects.bulk_create([
            Treatment(profile=self.profile, custom_medication_name=f'Medicamento fictício {number}',
                      dosage_instruction='Instrução fictícia', start_datetime=timezone.now())
            for number in range(30)
        ])
        Treatment.objects.create(profile=self.profile, custom_medication_name='Excluído fictício',
                                 dosage_instruction='Instrução fictícia', start_datetime=timezone.now(),
                                 deleted_at=timezone.now())
        Treatment.objects.create(profile=self.profile, custom_medication_name='Pausado fictício',
                                 dosage_instruction='Instrução fictícia', start_datetime=timezone.now(),
                                 status='PAUSADO')
        context = build_context(self.profile)
        self.assertEqual(len(context['allergies']), 30)
        self.assertEqual(len(context['medications']), 30)
        self.assertFalse(context.get('truncated', False))

    def test_quantity_and_size_omissions_keep_context_bounded(self):
        Allergy.objects.bulk_create([
            Allergy(profile=self.profile, allergen_name=f'Alergênio fictício {number}',
                    reaction_notes='Observação fictícia ' * 100)
            for number in range(31)
        ])
        context = build_context(self.profile)
        self.assertLess(len(context['allergies']), 30)
        self.assertTrue(context['truncated'])
        self.assertLessEqual(len(json.dumps(context)), 15000)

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
