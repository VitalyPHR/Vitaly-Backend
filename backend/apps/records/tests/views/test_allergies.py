from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from rest_framework.test import APIClient
from unittest.mock import patch

from apps.records.models import Allergen, AllergenMembership, Allergy, MedicationIngredient
from apps.treatments.models import MedicationsCatalog
from apps.users.models import GenderBiologic, Profile, ProfileTypes


@override_settings(CACHES={'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache'}})
class AllergyAPITest(TestCase):
    def setUp(self):
        self.owner = get_user_model().objects.create_user(email='allergy-owner@example.com', password='test-pass')
        self.other = get_user_model().objects.create_user(email='allergy-other@example.com', password='test-pass')
        self.profile = Profile.objects.create(
            owner_user=self.owner, profile_type=ProfileTypes.TITULAR,
            full_name='Pessoa Teste', gender_biologic=GenderBiologic.MASCULINO,
            date_of_birth='1990-01-01',
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.owner)
        fingerprint = patch('apps.users.permissions.FingerprintPermission.has_permission', return_value=True)
        fingerprint.start()
        self.addCleanup(fingerprint.stop)

    def test_selected_and_free_text_are_personal_and_require_profile_access(self):
        substance = Allergen.objects.create(name='Dipirona', kind=Allergen.Kind.SUBSTANCE)
        url = '/api/allergies/'
        selected = self.client.post(url, {
            'profile': str(self.profile.pk), 'allergen': substance.pk,
            'allergen_name': 'Minha dipirona', 'severity': 'GRAVE',
        }, format='json')
        self.assertEqual(selected.status_code, 201, selected.data)
        free_text = self.client.post(url, {
            'profile': str(self.profile.pk), 'allergen_name': 'Outro alérgeno',
        }, format='json')
        self.assertEqual(free_text.status_code, 201, free_text.data)
        self.assertIsNone(free_text.data['allergen'])
        self.assertEqual(Allergen.objects.count(), 1)
        duplicate = self.client.post(url, {
            'profile': str(self.profile.pk), 'allergen': substance.pk,
        }, format='json')
        self.assertEqual(duplicate.status_code, 400, duplicate.data)
        self.assertIn('allergen', duplicate.data)

        self.client.force_authenticate(user=self.other)
        self.assertEqual(self.client.get(url, {'profile_id': self.profile.pk}).status_code, 403)
        self.assertEqual(self.client.get(f"{url}{selected.data['id']}/").status_code, 403)
        self.assertEqual(self.client.patch(f"{url}{selected.data['id']}/", {'severity': 'LEVE'}, format='json').status_code, 403)
        self.assertEqual(self.client.delete(f"{url}{selected.data['id']}/").status_code, 403)

    def test_catalog_requires_authentication_and_searches_without_accents(self):
        Allergen.objects.create(name='Ácido acetilsalicílico', kind=Allergen.Kind.SUBSTANCE)
        self.client.force_authenticate(user=None)
        self.assertIn(self.client.get('/api/allergies/catalog/', {'q': 'acido'}).status_code, (401, 403))
        self.client.force_authenticate(user=self.owner)
        response = self.client.get('/api/allergies/catalog/', {'q': 'acido'})
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data[0]['name'], 'Ácido acetilsalicílico')

    def test_medication_alert_requires_direct_ingredient_or_clinical_class_evidence(self):
        substance = Allergen.objects.create(name='Dipirona', kind=Allergen.Kind.SUBSTANCE)
        second_substance = Allergen.objects.create(name='Cafeína', kind=Allergen.Kind.SUBSTANCE)
        group = Allergen.objects.create(name='Classe de teste', kind=Allergen.Kind.CLASS)
        med = MedicationsCatalog.objects.create(commercial_name='Produto teste', active_principle='Dipirona; Cafeína')
        MedicationIngredient.objects.create(medication=med, substance=substance, source='ANVISA/CMED')
        MedicationIngredient.objects.create(medication=med, substance=second_substance, source='ANVISA/CMED')
        membership = AllergenMembership.objects.create(group=group, substance=substance, source='RxClass ATC (RxCUI 123)')
        direct = Allergy.objects.create(profile=self.profile, allergen=substance, allergen_name='Dipirona')
        class_report = Allergy.objects.create(profile=self.profile, allergen=group, allergen_name=group.name)
        free_text = Allergy.objects.create(profile=self.profile, allergen_name='Outra coisa')

        def related(allergy):
            response = self.client.get(f'/api/allergies/{allergy.pk}/medications/')
            self.assertEqual(response.status_code, 200, response.data)
            return response.data

        direct_data = related(direct)
        self.assertEqual(direct_data['coverage'], 'partial')
        self.assertEqual([item['id'] for item in direct_data['results']], [med.pk])
        self.assertIn('contém a substância', direct_data['results'][0]['reason'])
        second_report = Allergy.objects.create(profile=self.profile, allergen=second_substance, allergen_name='Cafeína')
        self.assertEqual([item['id'] for item in related(second_report)['results']], [med.pk])
        self.assertEqual(related(class_report)['coverage'], 'unidentified')
        self.assertEqual(related(class_report)['results'], [])
        self.assertEqual(related(free_text)['coverage'], 'unidentified')

        membership.source = 'CLINICAL: fonte revisada de teste'
        membership.save(update_fields=['source'])
        class_data = related(class_report)
        self.assertEqual(class_data['coverage'], 'partial')
        self.assertEqual(len(class_data['results']), 1)
        self.assertIn('fonte revisada de teste', class_data['results'][0]['source'])
