from django.test import TestCase
from django.urls import reverse
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework import status
from apps.users.models import Profile, ProfileTypes, GenderBiologic
from apps.records.models import VaccinationRecord
from datetime import date, timedelta
from django.utils import timezone



User = get_user_model()


class VaccinationTest(TestCase):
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
        self.list_url = reverse('vaccination-list-create')

         # Datas de referência
        self.today = timezone.now().date()
        self.yesterday = self.today - timedelta(days=1)
        self.tomorrow = self.today + timedelta(days=1)
        self.in_10_days = self.today + timedelta(days=10)
        self.in_40_days = self.today + timedelta(days=40)


    def test_create_vaccination(self):
        data = {
            'profile': str(self.profile.id),
            'vaccine_name': 'COVID-19',
            'dose_label': '1ª dose',
            'batch_number': 'AB1234',
            'administered_at': '2024-01-01',
            'next_dose_due_at': '2024-02-01',
            'administered_at_location': 'Posto de Saúde Central'
        }
        response = self.client.post(self.list_url, data, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(VaccinationRecord.objects.count(), 1)

    def test_list_vaccinations(self):
        # Cria uma vacina
        VaccinationRecord.objects.create(
            profile=self.profile,
            vaccine_name='COVID-19',
            administered_at='2024-01-01'
        )
        response = self.client.get(self.list_url + f'?profile_id={self.profile.id}')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)

    def test_update_vaccination(self):
        vac = VaccinationRecord.objects.create(
            profile=self.profile,
            vaccine_name='COVID-19',
            administered_at='2024-01-01'
        )
        url = reverse('vaccination-detail', kwargs={'id': str(vac.id)})
        data = {'vaccine_name': 'COVID-19 (Moderna)'}
        response = self.client.patch(url, data, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        vac.refresh_from_db()
        self.assertEqual(vac.vaccine_name, 'COVID-19 (Moderna)')

    def test_delete_vaccination(self):
        vac = VaccinationRecord.objects.create(
            profile=self.profile,
            vaccine_name='COVID-19',
            administered_at='2024-01-01'
        )
        url = reverse('vaccination-detail', kwargs={'id': str(vac.id)})
        response = self.client.delete(url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(VaccinationRecord.objects.count(), 0)
    

    def test_days_until_next_dose_field(self):
        """Verifica se o campo days_until_next_dose é calculado corretamente."""
        # Cria vacina com próxima dose amanhã
        vac = VaccinationRecord.objects.create(
            profile=self.profile,
            vaccine_name='COVID-19',
            administered_at=self.today,
            next_dose_due_at=self.tomorrow
        )
        response = self.client.get(self.list_url + f'?profile_id={self.profile.id}')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['days_until_next_dose'], 1)  # amanhã = 1 dia

        # Cria vacina com próxima dose já passada
        vac2 = VaccinationRecord.objects.create(
            profile=self.profile,
            vaccine_name='Febre Amarela',
            administered_at=self.today - timedelta(days=30),
            next_dose_due_at=self.yesterday
        )
        response = self.client.get(self.list_url + f'?profile_id={self.profile.id}')
        self.assertEqual(response.data['count'], 2)
        # O campo deve ser -1 para a vacina com dose vencida (ontem)
        # Ordenação por data, então pega a última
        for item in response.data['results']:
            if item['vaccine_name'] == 'Febre Amarela':
                self.assertEqual(item['days_until_next_dose'], -1)

        # Cria vacina sem próxima dose (next_dose_due_at = None)
        vac3 = VaccinationRecord.objects.create(
            profile=self.profile,
            vaccine_name='Hepatite B',
            administered_at=self.today,
            next_dose_due_at=None
        )
        response = self.client.get(self.list_url + f'?profile_id={self.profile.id}')
        self.assertEqual(response.data['count'], 3)
        for item in response.data['results']:
            if item['vaccine_name'] == 'Hepatite B':
                self.assertIsNone(item['days_until_next_dose'])

    # ============================================================
    # TESTES DO FILTRO upcoming
    # ============================================================
    def test_upcoming_filter(self):
        """Verifica se o filtro upcoming=true retorna apenas vacinas com próxima dose futura."""
        # Cria vacinas com diferentes next_dose_due_at
        VaccinationRecord.objects.create(
            profile=self.profile,
            vaccine_name='Vacina A',
            administered_at=self.today,
            next_dose_due_at=self.yesterday  # vencida
        )
        VaccinationRecord.objects.create(
            profile=self.profile,
            vaccine_name='Vacina B',
            administered_at=self.today,
            next_dose_due_at=self.tomorrow  # futura
        )
        VaccinationRecord.objects.create(
            profile=self.profile,
            vaccine_name='Vacina C',
            administered_at=self.today,
            next_dose_due_at=None  # sem próxima dose
        )

        # Sem filtro: retorna todas
        response = self.client.get(self.list_url + f'?profile_id={self.profile.id}')
        self.assertEqual(response.data['count'], 3)

        # Com filtro upcoming=true: retorna apenas Vacina B
        response = self.client.get(
            self.list_url + f'?profile_id={self.profile.id}&upcoming=true'
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['vaccine_name'], 'Vacina B')
        self.assertEqual(response.data['results'][0]['days_until_next_dose'], 1)

    def test_upcoming_filter_with_days(self):
        """Verifica se o parâmetro days limita a busca de próximas doses."""
        # Cria vacinas com próxima dose em 10 dias e em 40 dias
        VaccinationRecord.objects.create(
            profile=self.profile,
            vaccine_name='Vacina D',
            administered_at=self.today,
            next_dose_due_at=self.in_10_days
        )
        VaccinationRecord.objects.create(
            profile=self.profile,
            vaccine_name='Vacina E',
            administered_at=self.today,
            next_dose_due_at=self.in_40_days
        )

        # Filtro com upcoming=true e days=30: deve retornar apenas Vacina D
        response = self.client.get(
            self.list_url + f'?profile_id={self.profile.id}&upcoming=true&days=30'
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['vaccine_name'], 'Vacina D')
        self.assertEqual(response.data['results'][0]['days_until_next_dose'], 10)

        # Filtro com upcoming=true e days=60: deve retornar Vacina D e E
        response = self.client.get(
            self.list_url + f'?profile_id={self.profile.id}&upcoming=true&days=60'
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 2)
        nomes = sorted([item['vaccine_name'] for item in response.data['results']])
        self.assertEqual(nomes, ['Vacina D', 'Vacina E'])

    # ============================================================
    # TESTE DE PERMISSÃO (opcional, para completar)
    # ============================================================
    def test_upcoming_filter_unauthorized(self):
        """Verifica que um usuário sem permissão não acessa vacinas de outro perfil."""
        
        other_user = User.objects.create_user(email='other@test.com', password='pass')
        other_profile = Profile.objects.create(
            owner_user=other_user,
            profile_type=ProfileTypes.TITULAR,
            full_name='Other User',
            gender_biologic=GenderBiologic.MASCULINO,
            date_of_birth='1990-01-01'
        )

        # Cria vacina para outro perfil
        VaccinationRecord.objects.create(
            profile=other_profile,
            vaccine_name='Vacina Secreta',
            administered_at=self.today,
            next_dose_due_at=self.tomorrow
        )

        # Tenta acessar com o usuário original (sem permissão)
        response = self.client.get(
            self.list_url + f'?profile_id={other_profile.id}&upcoming=true'
        )
        # A permissão HasProfileAccess deve bloquear, mas a view retorna 403 ou apenas não inclui?
        # No nosso caso, se não tem permissão, a view retorna 403.
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    # ============================================================
    # TESTE DE INTEGRAÇÃO DO FILTRO COM O FRONTEND (CENÁRIO REAL)
    # ============================================================
    def test_frontend_scenario_upcoming_doses(self):
        """Simula o cenário que o frontend usaria para mostrar 'Próximas doses'."""
        # Cria várias vacinas
        VaccinationRecord.objects.create(
            profile=self.profile,
            vaccine_name='Vacina 1 (passado)',
            administered_at=self.today - timedelta(days=30),
            next_dose_due_at=self.yesterday
        )
        VaccinationRecord.objects.create(
            profile=self.profile,
            vaccine_name='Vacina 2 (hoje)',
            administered_at=self.today,
            next_dose_due_at=self.today
        )
        VaccinationRecord.objects.create(
            profile=self.profile,
            vaccine_name='Vacina 3 (amanhã)',
            administered_at=self.today,
            next_dose_due_at=self.tomorrow
        )
        VaccinationRecord.objects.create(
            profile=self.profile,
            vaccine_name='Vacina 4 (sem dose)',
            administered_at=self.today,
            next_dose_due_at=None
        )

        # Frontend pede vacinas com próxima dose nos próximos 30 dias
        response = self.client.get(
            self.list_url + f'?profile_id={self.profile.id}&upcoming=true&days=30'
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        # Deve retornar apenas Vacina 2 (hoje) e Vacina 3 (amanhã)
        self.assertEqual(response.data['count'], 2)
        nomes = [item['vaccine_name'] for item in response.data['results']]
        self.assertIn('Vacina 2 (hoje)', nomes)
        self.assertIn('Vacina 3 (amanhã)', nomes)
        # days_until_next_dose deve ser calculado
        for item in response.data['results']:
            self.assertIsNotNone(item['days_until_next_dose'])
