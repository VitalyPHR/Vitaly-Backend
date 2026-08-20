from django.test import TestCase
from django.utils import timezone
from django.contrib.auth import get_user_model
from apps.records.models import CaregiverLink, StatusCaregiver, CaregiverPermissionLevel
from apps.records.serializers.caregiver import CaregiverInviteSerializer, CaregiverLinkSerializer
from apps.users.models import Profile, ProfileTypes, GenderBiologic
from unittest.mock import patch

User = get_user_model()


class CaregiverLinkSerializerTest(TestCase):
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
        self.link = CaregiverLink.objects.create(
            caregiver_user=self.caregiver_user,
            dependent_profile=self.dependent_profile,
            permission_level=CaregiverPermissionLevel.GESTAO_COMPLETA,
            status=StatusCaregiver.PENDENTE,
            invite_token="test-token-123",
            invited_email="caregiver@teste.com",
            invite_expires_at=timezone.now() + timezone.timedelta(days=7)
        )

    def test_serializer_fields(self):
        """Testa se todos os campos esperados estão presentes no serializer."""
        serializer = CaregiverLinkSerializer(self.link)
        data = serializer.data
        self.assertEqual(data["id"], str(self.link.id))
        self.assertEqual(str(data["caregiver_user"]), str(self.caregiver_user.id))
        self.assertEqual(data["caregiver_email"], "caregiver@teste.com")
        self.assertEqual(str(data["dependent_profile"]), str(self.dependent_profile.id))
        self.assertEqual(data["dependent_profile_name"], "Joãozinho Silva")
        self.assertEqual(data["permission_level"], CaregiverPermissionLevel.GESTAO_COMPLETA)
        self.assertEqual(data["status"], StatusCaregiver.PENDENTE)
        self.assertEqual(data["invited_email"], "caregiver@teste.com")