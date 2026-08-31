from django.test import TestCase
from django.contrib.auth import get_user_model
from apps.records.permissions import IsProfileOwner, HasProfileAccess
from apps.records.models import CaregiverLink, StatusCaregiver, CaregiverPermissionLevel
from apps.users.models import Profile, ProfileTypes, GenderBiologic
from rest_framework.test import APIRequestFactory
from rest_framework.views import APIView

User = get_user_model()


class IsProfileOwnerTest(TestCase):
    def setUp(self):
        self.factory = APIRequestFactory()
        self.user1 = User.objects.create_user(
            email="user1@teste.com",
            password="password123"
        )
        self.user2 = User.objects.create_user(
            email="user2@teste.com",
            password="password123"
        )
        self.profile = Profile.objects.create(
            owner_user=self.user1,
            profile_type=ProfileTypes.TITULAR,
            full_name="João Silva",
            cpf="12345678901",
            gender_biologic=GenderBiologic.MASCULINO,
            date_of_birth="1990-01-01"
        )
        self.permission = IsProfileOwner()

    def test_owner_has_permission(self):
        """Testa se o owner do perfil tem permissão."""
        request = self.factory.get('/')
        request.user = self.user1
        self.assertTrue(self.permission.has_object_permission(request, None, self.profile))

    def test_non_owner_has_no_permission(self):
        """Testa se um usuário que não é owner não tem permissão."""
        request = self.factory.get('/')
        request.user = self.user2
        self.assertFalse(self.permission.has_object_permission(request, None, self.profile))

    def test_unauthenticated_has_no_permission(self):
        """Testa se usuário não autenticado não tem permissão."""
        request = self.factory.get('/')
        request.user = None
        self.assertFalse(self.permission.has_object_permission(request, None, self.profile))


class HasProfileAccessTest(TestCase):
    def setUp(self):
        self.factory = APIRequestFactory()
        self.owner_user = User.objects.create_user(
            email="owner@teste.com",
            password="password123"
        )
        self.caregiver_user = User.objects.create_user(
            email="caregiver@teste.com",
            password="password123"
        )
        self.other_user = User.objects.create_user(
            email="other@teste.com",
            password="password123"
        )
        self.profile = Profile.objects.create(
            owner_user=self.owner_user,
            profile_type=ProfileTypes.TITULAR,
            full_name="João Silva",
            cpf="12345678901",
            gender_biologic=GenderBiologic.MASCULINO,
            date_of_birth="1990-01-01"
        )
        self.permission = HasProfileAccess()

    def test_owner_has_full_access(self):
        """Testa se o owner tem acesso total (GET e POST)."""
        # GET
        request = self.factory.get('/')
        request.user = self.owner_user
        self.assertTrue(self.permission.has_object_permission(request, None, self.profile))

        # POST
        request = self.factory.post('/')
        request.user = self.owner_user
        self.assertTrue(self.permission.has_object_permission(request, None, self.profile))

    def test_caregiver_gestao_completa_has_full_access(self):
        """Testa se cuidador com GESTAO_COMPLETA tem acesso total."""
        CaregiverLink.objects.create(
            caregiver_user=self.caregiver_user,
            dependent_profile=self.profile,
            permission_level=CaregiverPermissionLevel.GESTAO_COMPLETA,
            status=StatusCaregiver.ATIVO,
            invite_token="token1",
            invited_email="caregiver@teste.com",
            invite_expires_at=None
        )

        # GET
        request = self.factory.get('/')
        request.user = self.caregiver_user
        self.assertTrue(self.permission.has_object_permission(request, None, self.profile))

        # POST
        request = self.factory.post('/')
        request.user = self.caregiver_user
        self.assertTrue(self.permission.has_object_permission(request, None, self.profile))

    def test_caregiver_visualizacao_has_read_only(self):
        """Testa se cuidador com VISUALIZACAO tem apenas leitura."""
        CaregiverLink.objects.create(
            caregiver_user=self.caregiver_user,
            dependent_profile=self.profile,
            permission_level=CaregiverPermissionLevel.VISUALIZACAO,
            status=StatusCaregiver.ATIVO,
            invite_token="token2",
            invited_email="caregiver@teste.com",
            invite_expires_at=None
        )

        # GET - permitido
        request = self.factory.get('/')
        request.user = self.caregiver_user
        self.assertTrue(self.permission.has_object_permission(request, None, self.profile))

        # POST - bloqueado
        request = self.factory.post('/')
        request.user = self.caregiver_user
        self.assertFalse(self.permission.has_object_permission(request, None, self.profile))

    def test_caregiver_apenas_emergencia_has_no_access(self):
        """Testa se cuidador com APENAS_EMERGENCIA não tem acesso a prontuários gerais."""
        CaregiverLink.objects.create(
            caregiver_user=self.caregiver_user,
            dependent_profile=self.profile,
            permission_level=CaregiverPermissionLevel.APENAS_EMERGENCIA,
            status=StatusCaregiver.ATIVO,
            invite_token="token3",
            invited_email="caregiver@teste.com",
            invite_expires_at=None
        )

        # GET - bloqueado
        request = self.factory.get('/')
        request.user = self.caregiver_user
        self.assertFalse(self.permission.has_object_permission(request, None, self.profile))

        # POST - bloqueado
        request = self.factory.post('/')
        request.user = self.caregiver_user
        self.assertFalse(self.permission.has_object_permission(request, None, self.profile))

    def test_caregiver_inactive_has_no_access(self):
        """Testa se cuidador com vínculo inativo (PENDENTE/REVOGADO) não tem acesso."""
        CaregiverLink.objects.create(
            caregiver_user=self.caregiver_user,
            dependent_profile=self.profile,
            permission_level=CaregiverPermissionLevel.GESTAO_COMPLETA,
            status=StatusCaregiver.PENDENTE,  # Inativo
            invite_token="token4",
            invited_email="caregiver@teste.com",
            invite_expires_at=None
        )

        request = self.factory.get('/')
        request.user = self.caregiver_user
        self.assertFalse(self.permission.has_object_permission(request, None, self.profile))