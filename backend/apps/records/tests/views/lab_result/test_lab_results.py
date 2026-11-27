from datetime import date, timedelta
from django.test import TestCase
from django.urls import reverse
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework import status
from apps.users.models import Profile, ProfileTypes, GenderBiologic
from apps.records.models import LabResult, MedicalDocument, DocumentTypes

User = get_user_model()


class LabResultTest(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(email='test@test.com', password='pass')
        self.profile = Profile.objects.create(
            owner_user=self.user,
            profile_type=ProfileTypes.TITULAR,
            full_name='Test User',
            gender_biologic=GenderBiologic.MASCULINO,
            date_of_birth='1990-01-01'
        )
        self.client.force_authenticate(user=self.user)
        self.list_url = reverse('lab-result-list-create')

    # ============================================================
    # CREATE
    # ============================================================
    def test_create_lab_result(self):
        """Cria um resultado estruturado."""
        data = {
            'profile': str(self.profile.id),
            'test_name': 'Glicemia em jejum',
            'result_value': '95.5000',
            'result_unit': 'mg/dL',
            'reference_range_low': '70.0000',
            'reference_range_high': '99.0000',
            'collected_at': '2026-09-01',
        }
        response = self.client.post(self.list_url, data, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(LabResult.objects.count(), 1)
        self.assertEqual(response.data['is_above_reference'], False)
        self.assertEqual(response.data['is_below_reference'], False)

    def test_create_with_high_value(self):
        """Resultado acima da referência deve marcar is_above_reference=True."""
        data = {
            'profile': str(self.profile.id),
            'test_name': 'Glicemia em jejum',
            'result_value': '150.0000',
            'reference_range_high': '99.0000',
            'collected_at': '2026-09-01',
        }
        response = self.client.post(self.list_url, data, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['is_above_reference'], True)

    def test_create_unauthorized_profile(self):
        """Não pode criar resultado em perfil de outro usuário."""
        other = User.objects.create_user(email='other@test.com', password='pass')
        self.client.force_authenticate(user=other)
        data = {
            'profile': str(self.profile.id),
            'test_name': 'X',
            'collected_at': '2026-09-01',
        }
        response = self.client.post(self.list_url, data, format='json')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    # ============================================================
    # LIST
    # ============================================================
    def test_list_by_profile(self):
        LabResult.objects.create(
            profile=self.profile, test_name='Glicemia', collected_at='2026-09-01'
        )
        LabResult.objects.create(
            profile=self.profile, test_name='Colesterol', collected_at='2026-09-01'
        )
        response = self.client.get(self.list_url + f'?profile_id={self.profile.id}')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 2)

    def test_filter_by_test_name(self):
        LabResult.objects.create(
            profile=self.profile, test_name='Glicemia em jejum', collected_at='2026-09-01'
        )
        LabResult.objects.create(
            profile=self.profile, test_name='Colesterol total', collected_at='2026-09-01'
        )
        response = self.client.get(
            self.list_url + f'?profile_id={self.profile.id}&test_name=glicemia'
        )
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['test_name'], 'Glicemia em jejum')

    def test_filter_by_date_range(self):
        today = date.today()
        LabResult.objects.create(
            profile=self.profile, test_name='Antigo',
            collected_at=today - timedelta(days=60)
        )
        LabResult.objects.create(
            profile=self.profile, test_name='Recente',
            collected_at=today - timedelta(days=5)
        )
        response = self.client.get(
            self.list_url
            + f'?profile_id={self.profile.id}'
            + f'&from_date={(today - timedelta(days=30)).isoformat()}'
        )
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['test_name'], 'Recente')

    def test_latest_returns_one_per_test(self):
        """?latest=true retorna apenas o último resultado de cada test_name."""
        LabResult.objects.create(
            profile=self.profile, test_name='Glicemia',
            collected_at='2026-01-01', result_value='90'
        )
        LabResult.objects.create(
            profile=self.profile, test_name='Glicemia',
            collected_at='2026-09-01', result_value='95'
        )
        LabResult.objects.create(
            profile=self.profile, test_name='Colesterol',
            collected_at='2026-08-01', result_value='180'
        )
        response = self.client.get(
            self.list_url + f'?profile_id={self.profile.id}&latest=true'
        )
        self.assertEqual(response.data['count'], 2)  # 1 de cada test_name
        glicemia = next(r for r in response.data['results'] if r['test_name'] == 'Glicemia')
        self.assertEqual(glicemia['result_value'], '95.0000')

    def test_list_unauthorized(self):
        other = User.objects.create_user(email='other@test.com', password='pass')
        self.client.force_authenticate(user=other)
        response = self.client.get(self.list_url + f'?profile_id={self.profile.id}')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    # ============================================================
    # DETAIL
    # ============================================================
    def test_detail(self):
        result = LabResult.objects.create(
            profile=self.profile, test_name='Glicemia', collected_at='2026-09-01'
        )
        url = reverse('lab-result-detail', kwargs={'id': str(result.id)})
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['test_name'], 'Glicemia')

    def test_update(self):
        result = LabResult.objects.create(
            profile=self.profile, test_name='Glicemia', collected_at='2026-09-01',
            result_value='90'
        )
        url = reverse('lab-result-detail', kwargs={'id': str(result.id)})
        response = self.client.patch(url, {'result_value': '95.5'}, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        result.refresh_from_db()
        self.assertEqual(str(result.result_value), '95.5000')

    def test_soft_delete(self):
        result = LabResult.objects.create(
            profile=self.profile, test_name='Glicemia', collected_at='2026-09-01'
        )
        url = reverse('lab-result-detail', kwargs={'id': str(result.id)})
        response = self.client.delete(url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        # Não aparece no manager padrão
        self.assertFalse(LabResult.objects.filter(id=result.id).exists())
        # Mas aparece no all_objects (soft delete)
        self.assertTrue(LabResult.all_objects.filter(id=result.id).exists())
