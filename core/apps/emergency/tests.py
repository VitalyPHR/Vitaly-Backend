import datetime
from decimal import Decimal
from django.test import TestCase
from django.contrib.auth import get_user_model
from django.db import IntegrityError
from django.utils import timezone

# Importações do ecossistema Vitaly
from apps.records.models import Profile, ProfileTypes, GenderBiologic
from apps.emergency.models import (
    EmergencyProfile, BloodTypes, EmergencyContact,
    SosEventsLog, TriggerSource, StatusSosEvents,
    SosNotification, NotificationDeliveryStatus
)

User = get_user_model()

class EmergencyModelsTestCase(TestCase):

    def setUp(self):
        """Configura a infraestrutura de dados para os testes de emergência."""
        # 1. Criação do Usuário Titular e seu Perfil Principal
        self.user_titular = User.objects.create_user(email="titular@vitaly.com", password="password123")
        self.profile_titular = Profile.objects.create(
            owner_user=self.user_titular,
            profile_type=ProfileTypes.TITULAR,
            full_name="Alexandre Magno",
            gender_biologic=GenderBiologic.MASCULINO,
            date_of_birth=datetime.date(1990, 1, 1)
        )

        # 2. Criação de um Segundo Perfil (Necessário para testar colisões de Token)
        self.profile_dependente = Profile.objects.create(
            owner_user=self.user_titular,
            profile_type=ProfileTypes.DEPENDENTE_CRIANCA,
            full_name="Alexandre Filho",
            gender_biologic=GenderBiologic.MASCULINO,
            date_of_birth=datetime.date(2020, 5, 15)
        )

    ## --- Testes de EmergencyProfile ---

    def test_emergency_profile_creation_success(self):
        """Testa se a ficha de emergência é criada com sucesso com dados válidos."""
        ep = EmergencyProfile.objects.create(
            profile=self.profile_titular,
            public_token="token_seguro_qr_123",
            blood_type=BloodTypes.OP,
            weight_kg=Decimal("82.50"),
            is_organ_donor=True,
            allergies_list="Dipirona, Penicilina",
            continuous_medications="Insulina NPH",
            chronic_conditions_list="Diabetes Tipo 1"
        )
        self.assertIsNotNone(ep.id)
        self.assertEqual(ep.blood_type, BloodTypes.OP)
        self.assertTrue(ep.is_organ_donor)

    def test_emergency_profile_one_to_one_constraint(self):
        """Testa se o banco impede a criação de duas fichas de emergência para o mesmo Perfil."""
        # Cria a primeira ficha
        EmergencyProfile.objects.create(
            profile=self.profile_titular,
            public_token="token_primeiro"
        )
        # Tentar criar outra ficha vinculada ao MESMO perfil deve estourar erro de integridade (OneToOne)
        with self.assertRaises(IntegrityError):
            EmergencyProfile.objects.create(
                profile=self.profile_titular,
                public_token="token_segundo"
            )

    def test_emergency_profile_token_unique_constraint(self):
        """Testa se o banco impede tokens públicos duplicados entre usuários diferentes."""
        # Cria a ficha do titular com o token X
        EmergencyProfile.objects.create(
            profile=self.profile_titular,
            public_token="token_duplicado_validador"
        )
        # Tentar usar o MESMO token no perfil do dependente deve falhar
        with self.assertRaises(IntegrityError):
            EmergencyProfile.objects.create(
                profile=self.profile_dependente,
                public_token="token_duplicado_validador"
            )

    ## --- Testes de EmergencyContact ---

    def test_emergency_contact_creation_and_defaults(self):
        """Testa a criação de contatos de emergência e sua ordem de prioridade padrão."""
        contact = EmergencyContact.objects.create(
            profile=self.profile_titular,
            contact_name="Maria Mãe",
            phone_number="+5511999999999",
            relationship="Mãe"
        )
        self.assertIsNotNone(contact.id)
        self.assertEqual(contact.priority_order, 1) # Valida o valor default do modelo

    ## --- Testes do Sistema de Gatilhos SOS ---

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
        socorrista.delete()
        sos_event.refresh_from_db()
        self.assertIsNone(sos_event.resolved_by_user)
        self.assertEqual(sos_event.status, StatusSosEvents.RESOLVIDO)

    def test_sos_notification_delivery_and_contact_set_null(self):
        """Testa o envio de notificações e garante a persistência do log caso o contato seja apagado."""
        # Massa de dados mínima
        contact = EmergencyContact.objects.create(profile=self.profile_titular, contact_name="Pai", phone_number="123")
        sos_event = SosEventsLog.objects.create(profile=self.profile_titular, trigger_source=TriggerSource.APP_BUTTON)
        
        # Cria a notificação de SOS vinculada ao contato
        notification = SosNotification.objects.create(
            sos_event=sos_event,
            emergency_contact=contact
        )
        self.assertEqual(notification.delivery_status, NotificationDeliveryStatus.ENVIADO)

        # Se o contato de emergência for deletado do perfil, o log de notificação SOS enviado deve continuar existindo
        contact.delete()
        notification.refresh_from_db()
        self.assertIsNone(notification.emergency_contact)
        self.assertEqual(notification.sos_event, sos_event)