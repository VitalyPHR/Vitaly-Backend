from decimal import Decimal
from django.test import TestCase
from django.urls import reverse
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework import status
from apps.users.models import Profile, ProfileTypes, GenderBiologic
from apps.emergency.models import (
    EmergencyContact, SosEventsLog, SosNotification,
    StatusSosEvents, TriggerSource,
)

User = get_user_model()


class SosEventsTest(TestCase):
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
        self.trigger_url = reverse('sos-trigger')
        self.list_url = reverse('sos-event-list')

    # ============================================================
    # TRIGGER
    # ============================================================
    def test_trigger_sos_success(self):
        """Dispara SOS com sucesso."""
        EmergencyContact.objects.create(
            profile=self.profile, contact_name='Maria', phone_number='+5511999999999'
        )
        EmergencyContact.objects.create(
            profile=self.profile, contact_name='João', phone_number='+5511988888888'
        )

        data = {
            'profile_id': str(self.profile.id),
            'trigger_source': 'APP_BUTTON',
            'latitude': '-23.550520',
            'longitude': '-46.633308',
            'accuracy_meters': 10,
        }
        response = self.client.post(self.trigger_url, data, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['status'], StatusSosEvents.ALERTA_DISPARADO)
        self.assertEqual(SosEventsLog.objects.count(), 1)
        self.assertEqual(SosNotification.objects.count(), 2)
        self.assertEqual(len(response.data['notifications']), 2)

    def test_trigger_sos_no_contacts(self):
        """Dispara SOS sem contatos cadastrados (deve funcionar, mas sem notificações)."""
        data = {
            'profile_id': str(self.profile.id),
            'trigger_source': 'APP_BUTTON',
        }
        response = self.client.post(self.trigger_url, data, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(SosNotification.objects.count(), 0)

    def test_trigger_sos_unauthorized(self):
        """Outro usuário não pode disparar SOS."""
        other = User.objects.create_user(email='other@test.com', password='pass')
        self.client.force_authenticate(user=other)
        data = {'profile_id': str(self.profile.id), 'trigger_source': 'APP_BUTTON'}
        response = self.client.post(self.trigger_url, data, format='json')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_trigger_sos_unauthenticated(self):
        self.client.force_authenticate(user=None)
        data = {'profile_id': str(self.profile.id), 'trigger_source': 'APP_BUTTON'}
        response = self.client.post(self.trigger_url, data, format='json')
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    # ============================================================
    # LIST
    # ============================================================
    def test_list_sos_events(self):
        """Lista eventos SOS do perfil."""
        SosEventsLog.objects.create(
            profile=self.profile, trigger_source=TriggerSource.APP_BUTTON
        )
        SosEventsLog.objects.create(
            profile=self.profile, trigger_source=TriggerSource.WEARABLE_FALL_DETECT
        )
        response = self.client.get(self.list_url + f'?profile_id={self.profile.id}')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 2)

    def test_list_sos_events_filter_by_status(self):
        SosEventsLog.objects.create(
            profile=self.profile, trigger_source=TriggerSource.APP_BUTTON
        )
        SosEventsLog.objects.create(
            profile=self.profile, trigger_source=TriggerSource.APP_BUTTON,
            status=StatusSosEvents.RESOLVIDO
        )
        response = self.client.get(
            self.list_url + f'?profile_id={self.profile.id}&status=RESOLVIDO'
        )
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['status'], 'RESOLVIDO')

    def test_list_sos_events_unauthorized(self):
        other = User.objects.create_user(email='other@test.com', password='pass')
        self.client.force_authenticate(user=other)
        response = self.client.get(self.list_url + f'?profile_id={self.profile.id}')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    # ============================================================
    # RESOLVE
    # ============================================================
    def test_resolve_sos_event(self):
        """Marca o evento como RESOLVIDO."""
        event = SosEventsLog.objects.create(
            profile=self.profile, trigger_source=TriggerSource.APP_BUTTON
        )
        url = reverse('sos-event-resolve', kwargs={'id': str(event.id)})
        response = self.client.patch(url, {'status': 'RESOLVIDO'}, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        event.refresh_from_db()
        self.assertEqual(event.status, StatusSosEvents.RESOLVIDO)
        self.assertEqual(event.resolved_by_user, self.user)
        self.assertIsNotNone(event.resolved_at)

    def test_resolve_sos_false_alarm(self):
        event = SosEventsLog.objects.create(
            profile=self.profile, trigger_source=TriggerSource.APP_BUTTON
        )
        url = reverse('sos-event-resolve', kwargs={'id': str(event.id)})
        response = self.client.patch(url, {'status': 'FALSO_ALARME'}, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        event.refresh_from_db()
        self.assertEqual(event.status, StatusSosEvents.FALSO_ALARME)

    def test_resolve_sos_unauthorized(self):
        other = User.objects.create_user(email='other@test.com', password='pass')
        event = SosEventsLog.objects.create(
            profile=self.profile, trigger_source=TriggerSource.APP_BUTTON
        )
        self.client.force_authenticate(user=other)
        url = reverse('sos-event-resolve', kwargs={'id': str(event.id)})
        response = self.client.patch(url, {'status': 'RESOLVIDO'}, format='json')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    # ============================================================
    # DETAIL
    # ============================================================
    def test_detail_sos_event(self):
        event = SosEventsLog.objects.create(
            profile=self.profile, trigger_source=TriggerSource.APP_BUTTON
        )
        url = reverse('sos-event-detail', kwargs={'id': str(event.id)})
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['id'], str(event.id))
        self.assertEqual(response.data['trigger_source'], 'APP_BUTTON')

    def test_detail_sos_event_not_found(self):
        url = reverse('sos-event-detail', kwargs={'id': '00000000-0000-0000-0000-000000000000'})
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
