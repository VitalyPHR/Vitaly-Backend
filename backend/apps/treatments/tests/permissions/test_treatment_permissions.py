from unittest.mock import Mock
from django.contrib.auth import get_user_model
from django.utils import timezone
from apps.treatments.tests.base import BaseTreatmentsTestCase
from apps.treatments.models import Treatment, TreatmentSchedule
from apps.treatments.permissions import IsTreatmentOwnerOrCaregiver
from apps.records.models import CaregiverLink, StatusCaregiver

User = get_user_model()


class TreatmentPermissionsTestCase(BaseTreatmentsTestCase):

    def setUp(self):
        super().setUp()
        self.permission = IsTreatmentOwnerOrCaregiver()
        self.other_user = User.objects.create_user(email="estranho@vitaly.com", password="password123")
        self.caregiver_user = User.objects.create_user(email="cuidador@vitaly.com", password="password123")

        self.treatment = Treatment.objects.create(
            profile=self.profile,
            medication=self.med_a,
            dosage_instruction="1 comprimido",
            start_datetime=timezone.now()
        )
        self.schedule = TreatmentSchedule.objects.create(
            treatment=self.treatment,
            scheduled_datetime=timezone.now()
        )

    def test_owner_has_permission(self):
        """O titular do perfil possui permissão sobre o tratamento e agenda."""
        request = Mock()
        request.user = self.user
        self.assertTrue(self.permission.has_object_permission(request, None, self.treatment))
        self.assertTrue(self.permission.has_object_permission(request, None, self.schedule))

    def test_active_caregiver_has_permission(self):
        """Um cuidador com vínculo ATIVO possui permissão."""
        CaregiverLink.objects.create(
            dependent_profile=self.profile,
            caregiver_user=self.caregiver_user,
            status=StatusCaregiver.ATIVO
        )

        request = Mock()
        request.user = self.caregiver_user
        self.assertTrue(self.permission.has_object_permission(request, None, self.treatment))

    def test_unauthorized_user_denied(self):
        """Usuários sem vínculo com o perfil têm o acesso negado."""
        request = Mock()
        request.user = self.other_user
        self.assertFalse(self.permission.has_object_permission(request, None, self.treatment))