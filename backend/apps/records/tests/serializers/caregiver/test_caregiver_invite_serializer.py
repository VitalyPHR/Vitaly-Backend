from django.test import TestCase
from django.utils import timezone
from django.contrib.auth import get_user_model
from apps.records.models import CaregiverLink, StatusCaregiver, CaregiverPermissionLevel
from apps.records.serializers.caregiver import CaregiverInviteSerializer, CaregiverLinkSerializer
from apps.users.models import Profile, ProfileTypes, GenderBiologic
from unittest.mock import patch

User = get_user_model()


class CaregiverInviteSerializerTest(TestCase):
    def setUp(self):
        self.owner_user = User.objects.create_user(
            email="owner@teste.com",
            password="password123"
        )
        self.caregiver_user = User.objects.create_user(
            email="caregiver@teste.com",
            password="password123"
        )
        self.dependent_profile = Profile.objects.create(
            owner_user=self.owner_user,
            profile_type=ProfileTypes.DEPENDENTE_CRIANCA,
            full_name="Joãozinho Silva",
            cpf="12345678901",
            gender_biologic=GenderBiologic.MASCULINO,
            date_of_birth="2020-01-01"
        )
        self.valid_data = {
            "dependent_profile_id": str(self.dependent_profile.id),
            "caregiver_email": "caregiver@teste.com",
            "permission_level": CaregiverPermissionLevel.GESTAO_COMPLETA,
        }

    def test_valid_serializer(self):
        """Testa se um convite válido é criado corretamente."""
        serializer = CaregiverInviteSerializer(data=self.valid_data)
        self.assertTrue(serializer.is_valid())
        link = serializer.save()
        self.assertEqual(link.dependent_profile, self.dependent_profile)
        self.assertEqual(link.caregiver_user, self.caregiver_user)
        self.assertEqual(link.permission_level, CaregiverPermissionLevel.GESTAO_COMPLETA)
        self.assertEqual(link.status, StatusCaregiver.PENDENTE)
        self.assertIsNotNone(link.invite_token)
        self.assertIsNotNone(link.invite_expires_at)

    def test_invalid_profile_type(self):
        """Testa se um perfil que não é dependente (ex: TITULAR) é rejeitado."""
        titular_profile = Profile.objects.create(
            owner_user=self.owner_user,
            profile_type=ProfileTypes.TITULAR,
            full_name="João Silva",
            cpf="98765432100",
            gender_biologic=GenderBiologic.MASCULINO,
            date_of_birth="1990-01-01"
        )
        data = self.valid_data.copy()
        data["dependent_profile_id"] = str(titular_profile.id)
        serializer = CaregiverInviteSerializer(data=data)
        self.assertFalse(serializer.is_valid())
        self.assertIn("O perfil não é de um dependente.", str(serializer.errors))

    def test_profile_not_found(self):
        """Testa se um UUID inválido retorna erro."""
        data = self.valid_data.copy()
        data["dependent_profile_id"] = "00000000-0000-0000-0000-000000000000"
        serializer = CaregiverInviteSerializer(data=data)
        self.assertFalse(serializer.is_valid())
        self.assertIn("Perfil não encontrado.", str(serializer.errors))

    @patch('apps.records.tasks.send_caregiver_invite_email.delay')
    def test_send_email_on_create(self, mock_send_email):
        """Testa se o envio de email é chamado ao criar um convite."""
        serializer = CaregiverInviteSerializer(data=self.valid_data)
        self.assertTrue(serializer.is_valid())
        serializer.save()
        mock_send_email.assert_called_once_with(
            "caregiver@teste.com",
            mock_send_email.call_args[0][1],  # invite_token
            "Joãozinho Silva"
        )

    def test_prevent_duplicate_invite(self):
        """Testa se não é possível criar dois convites para o mesmo cuidador e dependente."""
        # Cria primeiro convite
        serializer1 = CaregiverInviteSerializer(data=self.valid_data)
        self.assertTrue(serializer1.is_valid())
        serializer1.save()

        # Tenta criar segundo convite
        serializer2 = CaregiverInviteSerializer(data=self.valid_data)
        self.assertFalse(serializer2.is_valid())
        self.assertIn("Já existe um convite pendente ou vínculo ativo", str(serializer2.errors))