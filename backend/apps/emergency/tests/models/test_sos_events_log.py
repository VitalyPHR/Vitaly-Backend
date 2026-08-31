from ..base import BaseEmergencyTestCase
from apps.emergency.models import (
    SosEventsLog, TriggerSource, StatusSosEvents,)
from decimal import Decimal
from apps.users.models import User
from django.utils import timezone



class SosEventsLogModelTest(BaseEmergencyTestCase):
    
    def test_sos_event_flow_and_user_set_null(self):
            """Testa o disparo de um evento SOS e o comportamento de SET_NULL ao deletar o usuário resolutor."""
            # Dispara o alerta SOS
            sos_event = SosEventsLog.objects.create(
                profile=self.profile_titular,
                trigger_source=TriggerSource.WEARABLE_FALL_DETECT,
                latitude=Decimal("-23.550520"),
                longitude=Decimal("-46.633308"),
                accuracy_meters=10
            )
            self.assertEqual(sos_event.status, StatusSosEvents.ALERTA_DISPARADO)
    
            # Simula o socorro chegando e o problema sendo resolvido por um socorrista/usuário
            socorrista = User.objects.create_user(email="socorrista@emergencia.com", password="password123")
            sos_event.status = StatusSosEvents.RESOLVIDO
            sos_event.resolved_by_user = socorrista
            sos_event.resolved_at = timezone.now()
            sos_event.save()
    
            # Garante que a exclusão do usuário resolutor não apaga o histórico do SOS do banco
            socorrista.hard_delete()
            sos_event.refresh_from_db()
            self.assertIsNone(sos_event.resolved_by_user)
            self.assertEqual(sos_event.status, StatusSosEvents.RESOLVIDO)