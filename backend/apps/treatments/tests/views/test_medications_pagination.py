from django.test import TestCase
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework import status

from apps.treatments.models import (
    MedicationsCatalog,
    MedicationInteraction,
    InteractionSeverity,
)

User = get_user_model()


class MedicationsCatalogPaginationTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        for i in range(45):
            MedicationsCatalog.objects.create(
                commercial_name=f'Medicamento {i:02d}',
                active_principle=f'Principio {i:02d}',
                anvisa_registration=f'8000000000{i:03d}',
            )

    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(email='t@t.com', password='pass')
        self.client.force_authenticate(user=self.user)
        self.url = '/api/medications/'

    def test_returns_paginated_response(self):
        """A resposta deve ter estrutura de paginação."""
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('count', response.data)
        self.assertIn('results', response.data)
        self.assertEqual(response.data['count'], 45)
        self.assertEqual(len(response.data['results']), 20)   # page_size default

    def test_second_page(self):
        response = self.client.get(self.url + '?page=2')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 20)
        self.assertIsNotNone(response.data['previous'])
        self.assertIsNotNone(response.data['next'])

    def test_custom_page_size(self):
        response = self.client.get(self.url + '?page_size=5')
        self.assertEqual(len(response.data['results']), 5)

    def test_page_size_max_limit(self):
        """page_size não pode passar de 100."""
        response = self.client.get(self.url + '?page_size=99999')
        self.assertLessEqual(len(response.data['results']), 100)

    def test_search_still_works(self):
        response = self.client.get(self.url + '?search=Medicamento 01')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(response.data['count'], 1)


class InteractionPaginationTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.meds = []
        for i in range(10):
            med = MedicationsCatalog.objects.create(
                commercial_name=f'Medicamento {i:02d}',
                active_principle=f'Principio {i:02d}',
                anvisa_registration=f'7000000000{i:03d}',
            )
            cls.meds.append(med)
        # med[0] interage com med[1..9]
        for i in range(1, 10):
            MedicationInteraction.objects.create(
                medication_a=cls.meds[0],
                medication_b=cls.meds[i],
                severity=InteractionSeverity.GRAVE if i % 2 else InteractionSeverity.LEVE,
                description=f'Interação {i}',
            )

    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(email='t2@t.com', password='pass')
        self.client.force_authenticate(user=self.user)
        self.url = '/api/interactions/'

    def test_requires_filter(self):
        """Sem filtro, deve retornar 400."""
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_filter_by_medication_id(self):
        response = self.client.get(
            self.url + f'?medication_id={self.meds[0].id}'
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 9)

    def test_filter_by_principle(self):
        response = self.client.get(self.url + '?principle=Principio 00')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 9)

    def test_filter_by_severity(self):
        response = self.client.get(
            self.url + f'?medication_id={self.meds[0].id}&severity=GRAVE'
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 5)  # i=1,3,5,7,9

    def test_pagination_in_interactions(self):
        """Também deve respeitar a paginação global (20 itens)."""
        response = self.client.get(
            self.url + f'?medication_id={self.meds[0].id}'
        )
        self.assertIn('count', response.data)
        self.assertIn('results', response.data)